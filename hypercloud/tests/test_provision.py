"""Provider fixtures: no SDK, credentials, external requests or real launches."""

import base64
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from hypercloud import provision as aws

SPEC = {
    'InstanceType': 'g5.2xlarge',
    'Hypervisor': 'nitro',
    'SupportedUsageClasses': ['on-demand'],
    'VCpuInfo': {'DefaultVCpus': 8},
    'MemoryInfo': {'SizeInMiB': 32768},
    'GpuInfo': {'Gpus': [{'Name': 'A10G', 'Manufacturer': 'NVIDIA', 'Count': 1}]},
    'NetworkInfo': {'NetworkCards': [{'NetworkCardIndex': 0, 'PeakBandwidthInGbps': 10.0}]},
    'EbsInfo': {'EbsOptimizedSupport': 'default', 'EncryptionSupport': 'supported'},
    'ProcessorInfo': {'SupportedArchitectures': ['x86_64']},
    'SupportedRootDeviceTypes': ['ebs'],
}
AMI = {
    'Name': aws.IMAGE + ' test',
    'ImageId': 'ami-test',
    'State': 'available',
    'Architecture': 'x86_64',
    'VirtualizationType': 'hvm',
    'EnaSupport': True,
    'RootDeviceType': 'ebs',
    'RootDeviceName': '/dev/test',
    'UsageOperation': 'RunInstances',
    'BlockDeviceMappings': [{'DeviceName': '/dev/test', 'Ebs': {'VolumeSize': 80}}],
}


def prices(unit, price):
    dimension = {'unit': unit, 'pricePerUnit': {'USD': price}}
    terms = {'terms': {'OnDemand': {'test': {'priceDimensions': {'test': dimension}}}}}
    return [{'PriceList': [json.dumps(terms)]}]


class Preflight(unittest.TestCase):
    def test_only_verified_driver_gpu_and_capacity(self):
        self.assertIn('A10G', aws.validate_hardware(SPEC, AMI, 100, (8, 6)))
        for invalid in [
            dict(SPEC, InstanceType='g6f.large'),
            dict(SPEC, MemoryInfo={'SizeInMiB': 16383}),
            dict(SPEC, VCpuInfo={'DefaultVCpus': 4}),
            dict(SPEC, GpuInfo={}),
            dict(SPEC, NetworkInfo={'NetworkCards': [{'NetworkCardIndex': 0, 'PeakBandwidthInGbps': 7}]}),
            dict(SPEC, NetworkInfo={'NetworkCards': [{'NetworkCardIndex': 0}]}),
            dict(SPEC, SupportedRootDeviceTypes=['instance-store']),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                aws.validate_hardware(invalid, AMI, 100, (7, 5))
        for field, bad in [
            ('Manufacturer', 'other'),
            ('Count', 0),
            ('GpuPartitionSize', 0.5),
            ('Name', 'unverified'),
        ]:
            spec = deepcopy(SPEC)
            spec['GpuInfo']['Gpus'][0][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                aws.validate_hardware(spec, AMI, 100, (7, 5))
        denied = dict(
            AMI, InstanceTypeSpecification={'UnsupportedInstanceTypes': [{'InstanceType': SPEC['InstanceType']}]}
        )
        for ami, size, compute in [
            (denied, 100, (7, 5)),
            (AMI, 99, (7, 5)),
            (AMI, 100, (8, 9)),
            (dict(AMI, Name='Ubuntu'), 100, (7, 5)),
            (dict(AMI, ProductCodes=['paid-software']), 100, (7, 5)),
            (
                dict(AMI, InstanceTypeSpecification={'SupportedInstanceTypes': [{'InstanceType': 'other'}]}),
                100,
                (7, 5),
            ),
        ]:
            with self.assertRaises(ValueError):
                aws.validate_hardware(SPEC, ami, size, compute)

    def test_ambiguous_or_missing_prices_block(self):
        pricing = Mock()
        for result in [[], prices('Hrs', '0'), prices('Hrs', '1') + prices('Hrs', '2')]:
            pricing.get_paginator.return_value.paginate.return_value = result
            with self.assertRaises(ValueError):
                aws.price(pricing, 'Hrs')

    def setUp(self):
        self.args = SimpleNamespace(
            type=SPEC['InstanceType'],
            region='test',
            ami=AMI['ImageId'],
            security_group='group',
            key='key',
            subnet='subnet',
            launch=False,
            min_compute=(7, 5),
            storage_gib=100,
        )
        self.pricing, self.ec2 = Mock(), Mock()
        self.pricing.get_paginator.return_value.paginate.side_effect = [
            prices('Hrs', '1.5'),
            prices('GB-Mo', '0.08'),
        ]
        self.ec2.describe_subnets.return_value = {
            'Subnets': [
                {'AvailabilityZone': 'testa', 'State': 'available', 'AvailableIpAddressCount': 4, 'VpcId': 'test'}
            ]
        }
        self.ec2.describe_vpcs.return_value = {'Vpcs': [{'InstanceTenancy': 'default'}]}
        self.ec2.describe_security_groups.return_value = {
            'SecurityGroups': [
                {
                    'VpcId': 'test',
                    'IpPermissions': [
                        {
                            'IpProtocol': 'tcp',
                            'FromPort': 22,
                            'ToPort': 22,
                            'IpRanges': [{'CidrIp': '10.0.0.0/24'}],
                            'Ipv6Ranges': [],
                        }
                    ],
                }
            ]
        }
        self.ec2.describe_key_pairs.return_value = {'KeyPairs': [{}]}
        self.ec2.describe_instance_type_offerings.return_value = {
            'InstanceTypeOfferings': [{'InstanceType': self.args.type, 'Location': 'testa'}]
        }
        self.ec2.describe_instance_types.return_value = {'InstanceTypes': [SPEC]}
        self.ec2.describe_images.return_value = {'Images': [AMI]}
        self.ec2.run_instances.return_value = {'Instances': [{'InstanceId': 'test-only'}]}
        printer = patch('builtins.print')
        printer.start()
        self.addCleanup(printer.stop)

    def test_no_shared_rate_for_dedicated_tenancy(self):
        self.args.launch = True
        self.ec2.describe_vpcs.return_value = {'Vpcs': [{'InstanceTenancy': 'dedicated'}]}
        with self.assertRaises(ValueError):
            aws.provision(self.ec2, self.pricing, self.args)
        self.pricing.get_paginator.assert_not_called()
        self.ec2.run_instances.assert_not_called()

    def test_default_never_launches(self):
        with patch('builtins.input') as prompt:
            aws.provision(self.ec2, self.pricing, self.args)
            prompt.assert_not_called()
        self.ec2.describe_images.assert_called_once_with(Owners=['amazon'], ImageIds=['ami-test'])
        self.ec2.run_instances.assert_not_called()

    def test_no_instance_on_noninteractive_or_wrong_confirmation(self):
        self.args.launch = True
        for tty in [True, False]:
            self.pricing.get_paginator.return_value.paginate.side_effect = [
                prices('Hrs', '1.5'),
                prices('GB-Mo', '0.08'),
            ]
            with (
                patch('sys.stdin.isatty', return_value=tty),
                patch('builtins.input', return_value='yes'),
                self.assertRaises(ValueError),
            ):
                aws.provision(self.ec2, self.pricing, self.args)
        self.ec2.run_instances.assert_not_called()

    def test_no_instance_on_failing_hardware(self):
        self.args.launch = True
        self.ec2.describe_instance_types.return_value = {'InstanceTypes': [dict(SPEC, GpuInfo={})]}
        with patch('builtins.input') as prompt, self.assertRaises(ValueError):
            aws.provision(self.ec2, self.pricing, self.args)
        prompt.assert_not_called()
        self.ec2.run_instances.assert_not_called()

    def test_confirmed_request_matches_plan_and_writes_price_snapshot(self):
        self.args.launch = True
        with (
            patch('sys.stdin.isatty', return_value=True),
            patch('builtins.input', return_value='PAY g5.2xlarge test 1.5+8'),
        ):
            aws.provision(self.ec2, self.pricing, self.args)
        self.ec2.run_instances.assert_called_once()
        params = self.ec2.run_instances.call_args.kwargs
        self.assertEqual(params['InstanceType'], self.args.type)
        self.assertEqual(params['MaxCount'], 1)
        self.assertFalse(params['NetworkInterfaces'][0]['AssociatePublicIpAddress'])
        self.assertEqual(params['BlockDeviceMappings'][0]['Ebs']['VolumeType'], 'gp3')
        quote = json.loads(base64.b64decode(params['UserData'].split('content: ')[1]))
        self.assertEqual((quote['hourly'], quote['storage_monthly']), ('1.5', '8'))
