#!/usr/bin/env python3
"""Offline IP answers from one downloaded OpenASN release. Standard library only.

    python3 offline_lookup.py manifest.json openasn.sqlite.gz 8.8.8.8 2001:4860:4860::8888
    python3 offline_lookup.py manifest.json openasn.sqlite.gz - < ips.txt
    python3 offline_lookup.py manifest.json openasn.sqlite.gz --credits

Never opens the network. Refuses to answer unless the download matches its manifest.
Implements the Tier A example in EXPORT_FORMATS.md (schema 1, core-v1, lookup policy 1).
"""
from contextlib import closing, contextmanager
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
import zlib

ASSET = "openasn.sqlite.gz"
SUPPORTED = {"schema_version": "1", "classification_profile": "core-v1",
             "lookup_policy_version": "1", "scope": "tier_a"}
SIGNALS = ("bad_asn", "vpn_provider", "mobile_carrier", "enterprise_gw", "cdn",
           "hosting_extra", "vpn_range", "datacenter_range")
FIELDS = ("asn", "as_org", "category", "network_role", "core_verdict", "core_sources")
# Lookup policy 1 answers these ranges itself. Do not swap in ipaddress.is_private.
SPECIAL = [(ipaddress.ip_network(cidr), verdict, source) for cidr, verdict, source in (
    ("0.0.0.0/8", "private", "special_reserved"), ("10.0.0.0/8", "private", "special_rfc1918"),
    ("100.64.0.0/10", "cgnat", "special_cgnat"), ("127.0.0.0/8", "private", "special_loopback"),
    ("169.254.0.0/16", "private", "special_link_local"),
    ("172.16.0.0/12", "private", "special_rfc1918"),
    ("192.168.0.0/16", "private", "special_rfc1918"),
    ("224.0.0.0/4", "private", "special_multicast"), ("240.0.0.0/4", "private", "special_reserved"),
    ("::1/128", "private", "special_loopback"), ("fc00::/7", "private", "special_ula"),
    ("fe80::/10", "private", "special_link_local"))]
# Nearest range at or below the address, then the containment test. Without
# the outer test an address in a gap would inherit the previous range.
QUERY = ("SELECT {cols} FROM (SELECT * FROM {table} WHERE start <= ? "
         "ORDER BY start DESC LIMIT 1) WHERE end >= ?")


class Refused(Exception):
    """The release files are missing, altered or from an unsupported contract."""


def read_bounded(path, limit):
    with open(path, "rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Refused(f"{path} exceeds this example's size limit")
    return data


def matches(data, entry):
    return len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"]


def verified_bytes(manifest_path, gz_path):
    try:
        manifest = json.loads(read_bounded(manifest_path, 4 << 20))
        (entry,) = [item for item in manifest["files"] if item["name"] == ASSET]
        export = entry["export"]
        plain = export["uncompressed"]
        rows = {k: export["records_by_family"][k] for k in ("ipv4", "ipv6")}
        if any(type(n) is not int or n < 0 for n in rows.values()):
            raise ValueError()
        for item, cap in ((entry, 64 << 20), (plain, 256 << 20)):
            if (type(item["bytes"]) is not int or not 0 < item["bytes"] <= cap
                    or not re.fullmatch("[0-9a-f]{64}", item["sha256"])):
                raise ValueError()
        build = manifest["build_id"]
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", build):
            raise ValueError()
    except (ValueError, KeyError, TypeError, RecursionError):
        raise Refused(f"{manifest_path} is not a manifest with one valid {ASSET} export") from None
    for key, value in SUPPORTED.items():
        if str(export.get(key)) != value:
            raise Refused(f"manifest {key} is {export.get(key)!r}, this example reads {value!r}")
    packed = read_bounded(gz_path, 64 << 20)
    if not matches(packed, entry):
        raise Refused(f"{gz_path} does not match the size and SHA-256 in the manifest")
    try:
        inflater = zlib.decompressobj(wbits=31)
        data = inflater.decompress(packed, plain["bytes"] + 1)
    except zlib.error as error:
        raise Refused(f"{gz_path} is not a valid gzip stream ({error})") from None
    if not inflater.eof or inflater.unused_data or not matches(data, plain):
        raise Refused(f"{gz_path} does not decode to the file the manifest describes")
    return data, build, rows


@contextmanager
def open_verified(manifest_path, gz_path):
    """Use one private snapshot per run. Never overwrite an existing database."""
    data, build, rows = verified_bytes(manifest_path, gz_path)
    with TemporaryDirectory(prefix="openasn-") as directory:
        path = Path(directory) / "openasn.sqlite"
        path.write_bytes(data)
        del data
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            meta = dict(db.execute("SELECT k, v FROM meta"))
            for key, value in dict(SUPPORTED, build_id=build).items():
                if meta.get(key) != value:
                    raise Refused(f"database {key} is {meta.get(key)!r}, expected {value!r}")
            if not meta.get("attribution") or not meta.get("license"):
                raise Refused("database is missing its attribution or license")
            for family, table in (("ipv4", "v4"), ("ipv6", "v6")):
                if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != rows[family]:
                    raise Refused(f"{family} row counts differ from the manifest")
                db.execute(QUERY.format(cols=", ".join(FIELDS + SIGNALS), table=table), (0, 0))
            yield db, meta


def lookup(db, meta, text):
    """Return the policy 1 answer for one IP literal. Raises ValueError otherwise."""
    if not isinstance(text, str) or not re.fullmatch(r"[0-9A-Fa-f:.]{2,45}", text):
        raise ValueError("expected one IP literal")
    # Reject shorthand and leading zeros before parsing, including mapped IPv4.
    if "." in text:
        octets = text.rsplit(":", 1)[-1].split(".")
        if len(octets) != 4 or any(not re.fullmatch(r"0|[1-9][0-9]{0,2}", s)
                                    or int(s) > 255 for s in octets):
            raise ValueError("expected four decimal octets")
    ip = ipaddress.ip_address(text)
    ip = getattr(ip, "ipv4_mapped", None) or ip
    answer = {"ip": text, "lookup_status": "unrouted", "verdict": "unknown", "sources": ["unrouted"],
              "asn": None, "as_org": None, "category": None, "network_role": None,
              "signals": dict.fromkeys(SIGNALS, False),
              "build_id": meta["build_id"], "scope": meta.get("scope")}
    for network, verdict, source in SPECIAL:
        if ip in network:
            return dict(answer, lookup_status="special", verdict=verdict, sources=[source])
    # IPv4 binds as an integer and IPv6 as 16 big-endian bytes, so no bit is rounded.
    key = int(ip) if ip.version == 4 else ip.packed
    sql = QUERY.format(cols=", ".join(FIELDS + SIGNALS), table=f"v{ip.version}")
    row = db.execute(sql, (key, key)).fetchone()
    if row is None:
        return answer
    found = dict(zip(FIELDS + SIGNALS, row))
    # Preserve nulls. The file format distinguishes a missing ASN from a stored zero.
    try:
        sources = json.loads(found["core_sources"])
    except (ValueError, TypeError):
        raise Refused("invalid core_sources in database") from None
    return dict(answer, lookup_status="matched", verdict=found["core_verdict"],
                sources=sources,
                signals={name: found[name] == 1 for name in SIGNALS},
                **{name: found[name] for name in FIELDS[:4]})


def main(argv, stdin=sys.stdin, out=sys.stdout, err=sys.stderr):
    if len(argv) < 3:
        print(__doc__.strip(), file=err)
        return 2
    try:
        with open_verified(*argv[:2]) as (db, meta):
            if argv[2:] == ["--credits"]:
                print(meta["attribution"], file=out)
                return 0
            print(f"OpenASN build {meta['build_id']}, scope {meta['scope']}, data "
                  f"{meta['license']}. Run with --credits for the required notices.", file=err)
            texts = argv[2:]
            if texts == ["-"]:
                texts = (line.rstrip("\r\n") for line in stdin if line.rstrip("\r\n"))
            failed = False
            for text in texts:
                try:
                    result = lookup(db, meta, text)
                except ValueError:
                    failed = True
                    result = {"ip": text, "error": "invalid_input"}
                print(json.dumps(result), file=out)
            return int(failed)
    except (Refused, OSError, sqlite3.Error) as error:
        print(f"refused. {error}", file=err)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
