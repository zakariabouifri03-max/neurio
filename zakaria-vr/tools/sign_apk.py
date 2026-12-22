#!/usr/bin/env python3
"""
APK Signature Scheme v2 signer for ZAKARIA VR.

Implements the whole-file v2 signature exactly as AOSP apksig does
(see build/tools/apksig — Apache-2.0): 1 MB chunked SHA-256 content
digests over (contents, central directory, EOCD), signing block inserted
immediately before the central directory.

Usage:
  sign_apk.py input.apk output.apk --debug
  sign_apk.py input.apk output.apk --keystore ks.p12 --alias a --storepass p

Verified independently by `apksigtool verify` (pip package).
"""
import argparse
import hashlib
import struct
import sys
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

V2_BLOCK_ID = 0x7109871A
SIG_ALG_RSA_PKCS1_SHA256 = 0x0103
MAGIC = b"APK Sig Block 42"
CHUNK = 1024 * 1024


def lp(data: bytes) -> bytes:
    """Length-prefixed (u32 LE) bytes."""
    return struct.pack("<I", len(data)) + data


def lp_seq(elems) -> bytes:
    return b"".join(lp(e) for e in elems)


def chunked_sha256(segments) -> bytes:
    """AOSP ApkSigningBlockUtils.computeOneMbChunkContentDigests (CHUNKED_SHA256)."""
    chunk_digests = b""
    count = 0
    for seg in segments:
        for off in range(0, len(seg), CHUNK):
            chunk = seg[off:off + CHUNK]
            h = hashlib.sha256()
            h.update(b"\xa5")
            h.update(struct.pack("<I", len(chunk)))
            h.update(chunk)
            chunk_digests += h.digest()
            count += 1
    final = hashlib.sha256()
    final.update(b"\x5a")
    final.update(struct.pack("<I", count))
    final.update(chunk_digests)
    return final.digest()


def eocd_offset(data: bytes) -> int:
    idx = data.rfind(b"PK\x05\x06")
    if idx < 0:
        raise ValueError("EOCD not found")
    # ensure it is the real EOCD (comment length matches)
    comment_len = struct.unpack_from("<H", data, idx + 20)[0]
    if idx + 22 + comment_len != len(data):
        # allow trailing slack but prefer exact
        if idx + 22 + comment_len > len(data):
            raise ValueError("EOCD comment overruns file")
    return idx


def build_signer_block(content_digest: bytes, cert: x509.Certificate,
                       private_key) -> bytes:
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    pub_der = cert.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    # signedData = LP(LP(digests) LP(certs) LP(additionalAttributes) LP(empty))
    digests = lp_seq([struct.pack("<I", SIG_ALG_RSA_PKCS1_SHA256) + lp(content_digest)])
    certs = lp_seq([cert_der])
    signed_data = lp_seq([digests, certs, b"", b""])

    signature = private_key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
    signatures = lp_seq([struct.pack("<I", SIG_ALG_RSA_PKCS1_SHA256) + lp(signature)])

    signer = lp_seq([signed_data, signatures, pub_der])
    # v2 block value = LP( LP(signer) ... )  ("length-prefixed sequence of
    # length-prefixed signer blocks")
    return lp(lp(signer))


def make_debug_identity():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "ZAKARIA VR Debug"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ZAKARIA VR"),
        x509.NameAttribute(NameOID.COUNTRY_NAME, "MA"),
    ])
    import datetime as _dt
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - _dt.timedelta(days=1))
        .not_valid_after(now + _dt.timedelta(days=3650))
        .sign(key, hashes.SHA256())
    )
    return key, cert


def load_keystore(path, alias, storepass):
    data = open(path, "rb").read()
    key, cert, _extra = pkcs12.load_key_and_certificates(
        data, storepass.encode())
    if key is None:
        raise SystemExit("no private key in keystore")
    return key, cert


def sign(input_path, output_path, key, cert):
    data = bytearray(open(input_path, "rb").read())
    eocd = eocd_offset(data)
    cd_offset = struct.unpack_from("<I", data, eocd + 16)[0]
    cd_size = struct.unpack_from("<I", data, eocd + 12)[0]
    if cd_offset + cd_size > eocd:
        raise ValueError("bad central directory bounds")

    content = bytes(data[:cd_offset])
    central = bytes(data[cd_offset:cd_offset + cd_size])
    eocd_bytes = bytes(data[eocd:])

    # Sizes are digest-independent, so we can fix the block size up front,
    # patch the EOCD, then digest the exact bytes the verifier will see.
    placeholder = b"\x00" * 32
    value = build_signer_block(placeholder, cert, key)
    pair = struct.pack("<Q", 4 + len(value)) + struct.pack("<I", V2_BLOCK_ID) + value
    block_size = 8 + len(pair) + 8 + len(MAGIC)     # total, used for EOCD patch
    sb_size = block_size - 8                        # value stored in both u64 fields
    signing_block = (struct.pack("<Q", sb_size) + pair +
                     struct.pack("<Q", sb_size) + MAGIC)
    assert len(signing_block) == block_size

    # For digesting, AOSP treats the EOCD's CD-offset field as the signing
    # block start (= the original, unsigned cd_offset) — i.e. the EOCD bytes
    # of the *unsigned* APK. The EOCD we write out, however, points at the
    # real central directory (after the block).
    patched_eocd = bytearray(eocd_bytes)
    struct.pack_into("<I", patched_eocd, 16, cd_offset + block_size)

    digest = chunked_sha256([content, central, eocd_bytes])
    value = build_signer_block(digest, cert, key)
    pair = struct.pack("<Q", 4 + len(value)) + struct.pack("<I", V2_BLOCK_ID) + value
    signing_block = (struct.pack("<Q", sb_size) + pair +
                     struct.pack("<Q", sb_size) + MAGIC)
    assert len(signing_block) == block_size, "digest must not change block size"

    out = content + signing_block + central + bytes(patched_eocd)
    with open(output_path, "wb") as f:
        f.write(out)
    print(f"[sign] v2-signed {input_path} -> {output_path} "
          f"(+{block_size} byte signing block, digest={digest[:8].hex()}…)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--keystore")
    ap.add_argument("--alias", default="zakaria-vr")
    ap.add_argument("--storepass", default="zakaria")
    args = ap.parse_args()

    if args.debug:
        key, cert = make_debug_identity()
    elif args.keystore:
        key, cert = load_keystore(args.keystore, args.alias, args.storepass)
    else:
        sys.exit("either --debug or --keystore is required")
    sign(args.input, args.output, key, cert)


if __name__ == "__main__":
    main()
