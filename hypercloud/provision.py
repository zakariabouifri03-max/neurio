"""Operator-only AWS EC2 preflight. No provider credentials or launch API in the server."""

import argparse
import base64
import json
import re
import sys
import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal

# Policy, not telemetry. Restrict support to full NVIDIA GPUs with documented
# compute capabilities and support in the AWS Ubuntu 24.04 OSS driver DLAMI.
SUPPORTED = {'g4dn': ('T4', (7, 5)), 'g5': ('A10G', (8, 6)), 'g6': ('L4', (8, 9))}
IMAGE = 'Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 24.04)'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def capability(value):
    if not re.fullmatch(r'\d+\.\d+', value):
        raise argparse.ArgumentTypeError('Expected major.minor compute capability')
    return tuple(map(int, value.split('.')))


def validate_hardware(spec, ami, size, minimum):
    kind = spec['InstanceType']
    family = kind.split('.')[0]
    require(
        family in SUPPORTED and spec['Hypervisor'] == 'nitro',
        'Unverified GPU passthrough or unsupported instance family',
    )
    require('on-demand' in spec['SupportedUsageClasses'], 'On-Demand not supported')
    require(spec['MemoryInfo']['SizeInMiB'] >= 16384, 'Need at least 16 GiB RAM')
    require(spec['VCpuInfo']['DefaultVCpus'] >= 8, 'Need at least 8 vCPUs')
    model, compute = SUPPORTED[family]
    gpus = spec.get('GpuInfo', {}).get('Gpus', [])
    require(
        len(gpus) == 1
        and gpus[0]['Manufacturer'].upper() == 'NVIDIA'
        and gpus[0]['Count'] >= 1
        and gpus[0].get('GpuPartitionSize', 1) == 1
        and gpus[0]['Name'].upper().removeprefix('NVIDIA ').removeprefix('TESLA ') == model,
        'No verified full NVIDIA GPU matching this instance family',
    )
    require(compute >= minimum, 'GPU compute capability below the workload requirement')
    network = spec['NetworkInfo']
    peak = next(
        (
            card.get('PeakBandwidthInGbps')
            for card in network['NetworkCards']
            if card['NetworkCardIndex'] == network.get('DefaultNetworkCardIndex', 0)
        ),
        None,
    )
    require(peak and peak >= 8, 'Cannot verify 8 Gbit/s peak on the primary network card')
    require(
        'ebs' in spec['SupportedRootDeviceTypes']
        and spec['EbsInfo']['EbsOptimizedSupport'] == 'default'
        and spec['EbsInfo']['EncryptionSupport'] == 'supported',
        'Encrypted optimized EBS required',
    )
    require(100 <= size <= 16384, 'Select 100–16384 GiB of gp3 SSD')

    # describe_images is also constrained to the Amazon owner. No generic Ubuntu
    # image, customer copy with a similar name, or third-party paid Marketplace AMI.
    require(
        ami['Name'].startswith(IMAGE)
        and ami['State'] == 'available'
        and ami['Architecture'] == 'x86_64'
        and 'x86_64' in spec['ProcessorInfo']['SupportedArchitectures']
        and ami['VirtualizationType'] == 'hvm'
        and ami['EnaSupport']
        and ami['RootDeviceType'] == 'ebs'
        and ami['UsageOperation'] == 'RunInstances'
        and not ami.get('ProductCodes')
        and ami.get('ImageAllowed', True),
        'A compatible Amazon Ubuntu 24.04 Base OSS NVIDIA driver DLAMI is required',
    )
    limits = ami.get('InstanceTypeSpecification', {})
    allowed = {item['InstanceType'] for item in limits.get('SupportedInstanceTypes', [])}
    denied = {item['InstanceType'] for item in limits.get('UnsupportedInstanceTypes', [])}
    require((not allowed or kind in allowed) and kind not in denied, 'The AMI does not support this instance type')
    disks = [mapping for mapping in ami['BlockDeviceMappings'] if 'Ebs' in mapping]
    require(
        len(disks) == 1
        and disks[0]['DeviceName'] == ami['RootDeviceName']
        and disks[0]['Ebs']['VolumeSize'] <= size,
        'Check AMI disk count and minimum volume size',
    )
    return f'{gpus[0]["Count"]} × NVIDIA {gpus[0]["Name"]} (compute {compute[0]}.{compute[1]}), {peak} Gbit/s peak'


def price(pricing, unit, **fields):
    filters = [{'Type': 'TERM_MATCH', 'Field': key, 'Value': value} for key, value in fields.items()]
    pages = pricing.get_paginator('get_products').paginate(ServiceCode='AmazonEC2', Filters=filters)
    rates = set()
    for page in pages:
        for offer in page['PriceList']:
            for term in json.loads(offer)['terms']['OnDemand'].values():
                for dimension in term['priceDimensions'].values():
                    if dimension['unit'] == unit:
                        rates.add(Decimal(dimension['pricePerUnit']['USD']))
    require(len(rates) == 1, f'Missing or ambiguous AWS On-Demand price ({unit})')
    rate = rates.pop()
    require(rate.is_finite() and rate > 0, 'No verifiable paid rate')
    return rate


def quote(pricing, region, kind, size):
    hourly = price(
        pricing,
        'Hrs',
        productFamily='Compute Instance',
        regionCode=region,
        instanceType=kind,
        operatingSystem='Linux',
        tenancy='Shared',
        preInstalledSw='NA',
        capacitystatus='Used',
        operation='RunInstances',
    )
    storage = price(pricing, 'GB-Mo', productFamily='Storage', regionCode=region, volumeApiName='gp3')
    return {
        'source': f'AWS EC2 · {region} · {kind}',
        'quoted_at': datetime.now(UTC).isoformat(),
        'hourly': format(hourly.normalize(), 'f'),
        'storage_monthly': format((storage * size).normalize(), 'f'),
    }


def one(values):
    require(len(values) == 1, 'Selected provider resource unavailable or ambiguous')
    return values[0]


def preflight(ec2, pricing, args):
    subnet = one(ec2.describe_subnets(SubnetIds=[args.subnet])['Subnets'])
    zone = subnet['AvailabilityZone']
    # The quote below is for standard regional, shared-tenancy capacity.
    require(re.fullmatch(re.escape(args.region) + '[a-z]', zone), 'Not a standard regional availability zone')
    vpc = one(ec2.describe_vpcs(VpcIds=[subnet['VpcId']])['Vpcs'])
    require(vpc['InstanceTenancy'] == 'default', 'Dedicated tenancy needs different pricing')
    require(subnet['State'] == 'available' and subnet['AvailableIpAddressCount'] > 0, 'Subnet unavailable')
    group = one(ec2.describe_security_groups(GroupIds=[args.security_group])['SecurityGroups'])
    require(group['VpcId'] == subnet['VpcId'], 'Security group and subnet must share a VPC')
    require(group['IpPermissions'], 'An existing private SSH ingress rule is required')
    for rule in group['IpPermissions']:
        require(
            rule['IpProtocol'] == 'tcp'
            and rule['FromPort'] == rule['ToPort'] == 22
            and not any(r['CidrIp'] == '0.0.0.0/0' for r in rule['IpRanges'])
            and not any(r['CidrIpv6'] == '::/0' for r in rule['Ipv6Ranges']),
            'Use a dedicated security group with restricted SSH ingress only',
        )
    one(ec2.describe_key_pairs(KeyNames=[args.key])['KeyPairs'])
    offering = one(
        ec2.describe_instance_type_offerings(
            LocationType='availability-zone',
            Filters=[{'Name': 'location', 'Values': [zone]}, {'Name': 'instance-type', 'Values': [args.type]}],
        )['InstanceTypeOfferings']
    )
    require(offering['InstanceType'] == args.type and offering['Location'] == zone, 'Unexpected zone offering')
    spec = one(ec2.describe_instance_types(InstanceTypes=[args.type])['InstanceTypes'])
    ami = one(ec2.describe_images(Owners=['amazon'], ImageIds=[args.ami])['Images'])
    require(spec['InstanceType'] == args.type and ami['ImageId'] == args.ami, 'Unexpected selection')
    description = validate_hardware(spec, ami, args.storage_gib, args.min_compute)
    rates = quote(pricing, args.region, args.type, args.storage_gib)
    print(f'{rates["source"]} · {zone} · {args.ami}\n{ami["Name"]}')
    print(
        f'{spec["VCpuInfo"]["DefaultVCpus"]} vCPUs, {spec["MemoryInfo"]["SizeInMiB"]} MiB RAM, '
        f'{args.storage_gib} GiB gp3 SSD, {description} (not guaranteed)'
    )
    print(
        f'Paid On-Demand: USD {rates["hourly"]}/hour + USD {rates["storage_monthly"]}/month for storage.\n'
        'Excludes transfer, taxes and other services. Storage costs continue when stopped.\n'
        'No capacity reservation. The desktop requires private SSH access and outbound package access.'
    )
    return ami['RootDeviceName'], rates


def provision(ec2, pricing, args):
    root, rates = preflight(ec2, pricing, args)
    if not args.launch:
        print('Preflight only. No instance requested.')
        return
    require(sys.stdin.isatty(), 'Paid provisioning requires an interactive terminal')
    confirmation = f'PAY {args.type} {args.region} {rates["hourly"]}+{rates["storage_monthly"]}'
    started = time.monotonic()
    answer = input(f'To launch ONE paid instance, type exactly: {confirmation}\n> ')
    require(
        answer == confirmation and time.monotonic() - started < 120,
        'Confirmation declined or expired; nothing requested',
    )
    data = base64.b64encode(json.dumps(rates).encode()).decode()
    cloud_init = (
        '#cloud-config\nwrite_files:\n  - path: /etc/hypercloud/pricing.json\n'
        f"    permissions: '0644'\n    encoding: b64\n    content: {data}\n"
    )
    result = ec2.run_instances(
        ImageId=args.ami,
        InstanceType=args.type,
        KeyName=args.key,
        MinCount=1,
        MaxCount=1,
        ClientToken=str(uuid.uuid4()),
        UserData=cloud_init,
        MetadataOptions={'HttpTokens': 'required'},
        NetworkInterfaces=[
            {
                'DeviceIndex': 0,
                'SubnetId': args.subnet,
                'Groups': [args.security_group],
                'AssociatePublicIpAddress': False,
                'DeleteOnTermination': True,
            }
        ],
        BlockDeviceMappings=[
            {
                'DeviceName': root,
                'Ebs': {
                    'VolumeType': 'gp3',
                    'VolumeSize': args.storage_gib,
                    'Encrypted': True,
                    'DeleteOnTermination': True,
                },
            }
        ],
        TagSpecifications=[{'ResourceType': 'instance', 'Tags': [{'Key': 'Name', 'Value': 'HyperCloud PC'}]}],
    )
    instance = result['Instances'][0]
    print('Paid instance requested:', instance['InstanceId'], instance.get('PrivateIpAddress', ''))
    print('After it boots, install the agent over SSH. Stop or terminate via EC2 when done.')


def main():
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ['region', 'type', 'ami', 'subnet', 'security-group', 'key']:
        parser.add_argument('--' + flag, required=True)
    parser.add_argument('--storage-gib', type=int, default=100)
    parser.add_argument('--min-compute', type=capability, default=(7, 5))
    parser.add_argument('--launch', action='store_true', help='Request interactive paid confirmation')
    args = parser.parse_args()
    try:
        provision(
            boto3.client('ec2', region_name=args.region), boto3.client('pricing', region_name='us-east-1'), args
        )
    except (BotoCoreError, ClientError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f'Stopped: {exc}\n')


if __name__ == '__main__':
    main()
