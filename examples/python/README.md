# Look up IPv4 and IPv6 addresses offline

Use [offline_lookup.py](offline_lookup.py) with Python 3.9.5 or later and the
standard library, including SQLite. You can check one IP or a list without
sending the addresses to a service. The script prints each input address in
its output, so keep that file private too.

## Try it

In this directory, download the manifest and compressed database from the same
release. Use a fresh directory for a new build. This Bash example fetches the
[fixed snapshot](https://huggingface.co/datasets/openasn/openasn/tree/741a8fb480118b1a0e3d35db30e5096fbc976020)
that produced the output below. To change the date, pick a [dated release](../../README.md#what-you-get)
and set `release` to its download directory.

```bash
(
  set -eu
  mkdir snapshot
  release=https://huggingface.co/datasets/openasn/openasn/resolve/741a8fb480118b1a0e3d35db30e5096fbc976020
  for file in manifest.json openasn.sqlite.gz; do
    curl -fsSL "$release/$file" -o "snapshot/$file"
  done
)
```

You can now disconnect. The script makes no network requests.

```bash
python3 offline_lookup.py snapshot/manifest.json snapshot/openasn.sqlite.gz 8.8.8.8 2001:4860:4860::8888
```

```jsonl
{"ip": "8.8.8.8", "lookup_status": "matched", "verdict": "hosting", "sources": ["x4b_dc"], "asn": 15169, "as_org": "Google", "category": "hosting", "network_role": "midsize_transit", "signals": {"bad_asn": true, "vpn_provider": false, "mobile_carrier": false, "enterprise_gw": false, "cdn": false, "hosting_extra": false, "vpn_range": false, "datacenter_range": true}, "build_id": "2026-12-26T19:06:33Z", "scope": "tier_a"}
{"ip": "2001:4860:4860::8888", "lookup_status": "matched", "verdict": "hosting", "sources": ["asn_bad_asn", "asn_category"], "asn": 15169, "as_org": "Google", "category": "hosting", "network_role": "midsize_transit", "signals": {"bad_asn": true, "vpn_provider": false, "mobile_carrier": false, "enterprise_gw": false, "cdn": false, "hosting_extra": false, "vpn_range": false, "datacenter_range": false}, "build_id": "2026-12-26T19:06:33Z", "scope": "tier_a"}
```

Both addresses were announced by AS15169 in this snapshot. The IPv4 answer
comes from a data center range. The IPv6 answer comes from two ASN signals.
Check `sources` to see which rules produced the label.

For private input, pass `-` and read one address per line from a file. This
keeps IPs out of your command history. Blank lines are skipped. The script
writes one JSON object per input, in order, and sends build details to stderr.

```bash
python3 offline_lookup.py snapshot/manifest.json snapshot/openasn.sqlite.gz - < ips.txt
```

Print the notices that must travel with the data.

```bash
python3 offline_lookup.py snapshot/manifest.json snapshot/openasn.sqlite.gz --credits
```

## How to read an answer

| `lookup_status` | What it means |
|---|---|
| `matched` | A row covers the address. It can still have a null `asn` or `as_org`. |
| `unrouted` | The snapshot has no row for this IP. The verdict is `unknown`. |
| `special` | [Policy 1](../../EXPORT_FORMATS.md#72-special-ranges) answers directly. It includes private, loopback, link-local and carrier-grade NAT space, plus IPv4 multicast and reserved blocks. Documentation ranges and IPv6 multicast still go through the database. |

For a matched address, `verdict`, `sources` and `signals` come from
the precomputed `core_verdict`, `core_sources` and flag columns.
[The result contract](../../EXPORT_FORMATS.md#73-the-result) lists every field.
An IPv4-mapped IPv6 address uses the IPv4 table and retains the original input
string in `ip`.

- The label describes a network at one point in time. It cannot identify a
  visitor, prove they used a VPN or establish where they were. The separate
  `asn-categories.csv` may list the operator’s country by ASN. SQLite omits it.
- This is the downloadable core (`scope` is `tier_a`). The website also checks
  separate lists, including Tor exits and privacy relays. [See how the tiers work](../../README.md#architecture-the-three-tiers).
- `bad_asn` is a hosting signal from a list of cloud and colocation networks.
  It cannot establish abuse. An absent `as_org` means the release has no public
  name to show for this ASN.
- Compare `build_id` with the date of the activity. This example never updates
  itself. Keep your release files and the manifest digest for repeatable results.

## What the script verifies

It checks the size and SHA-256 of both the download and the decoded bytes. It
rejects trailing data and extra gzip members. It reads a private, read-only
SQLite copy from a temporary directory, checks the build ID, schema major,
classification profile, scope, lookup policy and row counts, then removes the
copy when it closes. It leaves existing databases alone.

The manifest is unsigned. Use a trusted HTTPS source for both files. A hash
only verifies that the file matches the supplied manifest. This example holds
the download and decoded bytes in memory and caps the manifest, compressed
file and decoded file at 4, 64 and 256 MiB respectively. The example snapshot
needs about 45 MB of temporary disk space.

- Exit 0 means every input was valid, including any with an unknown verdict.
- Exit 1 means at least one invalid input. That row contains
  `{"ip":"…","error":"invalid_input"}`. Use a bare IPv4 or IPv6 literal.
  Hostnames, CIDR blocks, ports, brackets, surrounding spaces and zone IDs fail.
- Exit 2 means invalid usage or an error reading or verifying the release.
  Discard the output. A failed release check prints `refused` and the reason.

## Credits and license

The example code is MIT ([LICENSE-CODE](../../LICENSE-CODE)). OpenASN’s own
data contributions are CC0. Upstream sources keep their terms. Use
`--credits` to keep the notices with any copy you redistribute.
See [ATTRIBUTION.md](../../ATTRIBUTION.md).

This product utilizes data provided by RouteViews (www.routeviews.org). Use of this data is subject to the CC BY 4.0 license.

## Tests

From this directory in a checkout, run the synthetic and policy fixture tests.
The second command also checks the downloaded snapshot.

```bash
python3 -m unittest -v
OPENASN_DIST=snapshot python3 -m unittest -v
```
