# OASN binary artifact format — v1

This is the byte-exact specification for `openasn-ipv4.bin` and
`openasn-ipv6.bin`. Two independent implementations exist and MUST stay in
lockstep with this document:

- writer + reference reader: `pipeline/lib/binary.rb` in [`openasn/openasn-pipeline`](https://github.com/openasn/openasn-pipeline)
- production reader: `lib/openasn/binary_format.rb` in [`openasn/openasn-ruby`](https://github.com/openasn/openasn-ruby)

Any byte-layout change requires bumping `format_version` and coordinating a
gem release that understands both versions. Do not "extend compatibly" —
readers reject unknown versions on purpose (a half-understood artifact is
worse than a failed update, which keeps last-good data).

> [!NOTE]
> You may not need this document. The same Tier A core is also specified as
> SQLite, range CSV, and MMDB projections, where classification is already
> materialized and no bit offsets are involved:
> [EXPORT_FORMATS.md](EXPORT_FORMATS.md). This file remains the byte contract
> for the native artifacts, which the exports never change.

All integers are **big-endian** (network order). All ranges are inclusive
`[start, end]`. Within every layer, records are sorted ascending by `start`
and are non-overlapping.

## Header — 32 bytes

| offset | size | field | value |
|---|---|---|---|
| 0 | 4 | magic | `"OASN"` (0x4F 0x41 0x53 0x4E) |
| 4 | 1 | format_version | `0x01` |
| 5 | 1 | address_family | `0x04` (IPv4) or `0x06` (IPv6) |
| 6 | 2 | reserved | `0x0000` |
| 8 | 8 | build_unix_ts | u64, seconds since epoch, UTC |
| 16 | 4 | base_record_count | u32 |
| 20 | 4 | vpn_overlay_count | u32 |
| 24 | 4 | dc_overlay_count | u32 |
| 28 | 4 | relay_overlay_count | u32 — always 0 in the canonical artifact (relay data is Tier B, applied client-side); the slot exists so a future edition can ship prebuilt overlays without a format bump |

Layers follow the header immediately, concatenated in header order:
base, vpn, dc, relay.

## Layer 1 — base records

IP-to-ASN backbone with classification flags baked in.

| family | record layout | size |
|---|---|---|
| IPv4 | start u32 · end u32 · asn u32 · flags u16 | 14 bytes |
| IPv6 | start u128 · end u128 · asn u32 · flags u16 | 38 bytes |

### flags (u16) bit layout

| bits | meaning | values |
|---|---|---|
| 0–3 | category | 0=nil 1=isp 2=hosting 3=business 4=education_research 5=government_admin (6–15 reserved) |
| 4–7 | network_role | 0=nil 1=tier1_transit 2=major_transit 3=midsize_transit 4=access_provider 5=content_network 6=stub (7–15 reserved) |
| 8 | bad_asn | membership in brianhama/bad-asn-list |
| 9 | vpn_provider | `data/overrides/vpn_provider.txt` |
| 10 | mobile_carrier | `data/overrides/mobile_carrier.txt` |
| 11 | enterprise_gw | `data/overrides/enterprise_gateway.txt` |
| 12 | cdn | `data/overrides/cdn.txt` |
| 13 | hosting_extra | `data/overrides/hosting_extra.txt` |
| 14–15 | reserved | must be written as 0, must be ignored by readers |

Category/role values come from ipverse as-metadata after applying
`data/overrides/corrections.yml` and `eyeball_confirm.txt` (see
`pipeline/compile.rb` for the exact precedence between those inputs).

## Layers 2–4 — vpn / dc / relay overlays

These layers store merged ranges. OpenASN combines adjacent or overlapping
intervals within each layer. It builds the VPN and data center layers from
X4BNet's address and ASN lists, expanding network numbers against the routing
backbone. A single address can match both layers. Check each separately to
retain the evidence behind the winning label.

| family | record layout | size |
|---|---|---|
| IPv4 | start u32 · end u32 | 8 bytes |
| IPv6 | start u128 · end u128 | 32 bytes |

In v1 canonical artifacts the IPv6 vpn/dc overlay counts are 0 (the
upstream overlay source, X4BNet, is IPv4-only). IPv6 VPN/hosting signal
comes from ASN-level flags instead. Readers must not assume zero, though —
they read whatever the header declares.

## Reading strategy (why this format is fast)

Fixed-size records mean the file needs no index: a binary search over the
raw bytes serves lookups directly. For unsigned big-endian keys, bytewise
string comparison equals numeric comparison, so one search routine handles
IPv4 (4-byte keys) and IPv6 (16-byte keys) identically. Measured on the
proven prototype of this exact strategy: ~19µs/lookup pure Ruby over 433k
records, ~6MB resident. Readers MAY also unpack layers into integer arrays
for ~2µs lookups at ~8x the memory (the gem's `:arrays` mode).

## Sidecar: `openasn-orgs.bin` ("OORG" v1)

ASN → organization name, optional richness (clients work fully without it;
`as_org` is simply nil until it's downloaded). All integers big-endian.

| offset | size | field |
|---|---|---|
| 0 | 4 | magic `"OORG"` |
| 4 | 1 | version `0x01` |
| 5 | 3 | reserved (zeros) |
| 8 | 4 | entry_count u32 |
| 12 | 4 | blob_size u32 |

Then: index of `entry_count × (asn u32 · blob_offset u32)` sorted by asn,
then the UTF-8 name blob. An entry's name length = next entry's offset −
its own (last entry runs to `blob_size`). Names are truncated to 96 bytes
on valid UTF-8 boundaries.

**Where the names come from.** CC0 sources only, first hit wins:
`data/overrides/org_names.txt` (our curated names, one source URL per
line), then Wikidata P3797 item labels (CC0; statements that rest only on
registry or aggregator references are excluded). An ASN with neither has
**no entry**, and readers MUST treat that as "no name" (`as_org` nil),
exactly as before.

Before 2026-09 the names were ipverse as-metadata descriptions (~125k),
which are bulk RIR WHOIS `descr` strings. Those left the CC0 core under
DECISIONS.md D-SRC-2 (org names). The byte layout, the version byte
(`0x01`) and the meaning of an entry ("this ASN's organization name") are
unchanged, so there is **no format_version bump**. What changed is
coverage: a few hundred to a few thousand entries instead of ~125k.
Clients that want the WHOIS names can fetch them locally with the
`ipverse_org_names` recipe (`maps_to: "as_org"`) in `fetch-manifest.json`.
The canonical sidecar name always wins over a recipe name.

## Companion table: `asn-categories.csv`

A plain CSV for people and spreadsheets, CC0 like the rest. It has no
magic, no version field and no byte layout, so `format_version` does not
apply to it: that field lives in the OASN header and versions the bytes
above. The CSV's contract is its header and column order, which do not
change:

    asn,org,country,category,network_role,openasn_flags

- `org`: the CC0 name (`data/overrides/org_names.txt`, then Wikidata), or
  empty. Never a WHOIS description (DECISIONS.md D-SRC-2).
- `country` records where the ASN’s operator is based when known
  (`data/overrides/asn_country.txt`, then Wikidata). Otherwise it is empty.
  Values use ISO 3166-1 alpha-2 plus the [user-assigned code
  XK](https://op.europa.eu/en/web/eu-vocabularies/countries-and-territories)
  for Kosovo. It is independent of the registry country (D-SRC-2, country)
  and cannot locate an IP address. Occupied and breakaway territories carry
  the recognised state (UA, GE, MD, CY). Hong Kong and Macau carry HK and MO.
- `category`, `network_role`, `openasn_flags`: the same values the flags
  word carries (layer 1 above); flags are `|`-separated names.

**Row set** (since 2026-09, coordinator decision CD-19d): one row per ASN
that is routed in our backbone (it originates a base range in
`openasn-ipv4.bin` or `openasn-ipv6.bin`) or that carries at least one
field (org, country, category or role, flag), in ascending ASN order.
Before, every ASN on ipverse's assigned-ASN list got a row; the unrouted
rows with no field (about 5,000) are no longer written. That changes which
rows exist, not what a row means, and no binary byte changes, so it needed
no `format_version` bump. A reader that looks up an ASN and finds no row
should treat it as "nothing known", exactly as it treats an empty cell.

The assignment feed is one source of fields. Its absence cannot suppress
an observed origin or a value from another source. The catalog and the
organization sidecar exclude AS0, AS23456 (AS_TRANS), AS64496–AS131071
and AS4200000000–AS4294967295. See the [IANA AS number table](https://www.iana.org/assignments/as-numbers/as-numbers.xhtml).

**Reading older builds.** The `2026-12-26T10:52:06Z` CSV missed four
observed origins and some enriched ASNs that were absent from the
assignment feed. Its sidecar also included two private-use numbers.
When replaying those files, use the native address tables for routes,
ignore special-use numbers and allow for missing CSV rows. The correction
preserves the CSV header and the binary layout.

## Integrity

`manifest.json` in every release carries the SHA-256, byte size, and record
count of each artifact, plus per-source provenance (upstream URL, license,
license-file SHA-256, fetched_at). Clients MUST verify the SHA-256 of a
downloaded artifact against the manifest before atomically swapping it in.
`SHA256SUMS` (sha256sum -c compatible) is provided for humans and shell.

### Source checks

Each `sources[]` entry retains its `id`, `url`, `license`, `license_sha256` and
`fetched_at`. The last field records the oldest known full download among
a source's inputs. The local `openasn-overrides` checkout uses the build ID.
The optional `ipverse-as-ip-blocks` source has no single fetch date and keeps
a null `fetched_at`. None of these dates describes when the publisher
originally wrote the data.

Builds that record checks add three fields together. Older releases can
omit all three. Readers should ignore unfamiliar fields.

- **`checked_at`** is the oldest of the last successful HTTP checks for
  the inputs used. A 200 downloads bytes. A 304 confirms the cached copy
  after a conditional request. If any check time is missing, or there are
  no recorded inputs, this field is null.
- **`cache_status`** describes how this build obtained the data. A prior
  check can still appear after an outage, so read both fields together.
- **`inputs`** lists the files used, sorted by relative cache `key`. Each
  record has `key`, `fetched_at`, `checked_at`, `sha256` and `cache_status`.
  File dates are UTC timestamps such as `2026-12-26T09:59:02Z` or null.
  The lowercase SHA-256 covers the bytes read and is null when unobserved.
  A key identifies a cached input, never a URL to fetch. Optional prefix
  files that returned 404 provide no input and have no row.

| Status | Meaning for the source |
|---|---|
| `fallback` | At least one request failed and the build used a cached copy, possibly a RouteViews dump from an earlier slot. |
| `unknown` | The build has no record for an input or used no files for this source. |
| `offline` | The build used cached bytes without contacting the source. |
| `revalidated` | The build confirmed every input and at least one was unchanged (304). |
| `downloaded` | Every input was downloaded in full (200). |
| `local` | The build read the OpenASN checkout. This status appears only on a source with an empty input list and null check time. |

When files have different statuses, the first applicable row wins.
For example, three confirmed X4BNet files and one cached after an error
give the source `fallback`. Check the four input rows to see which one
failed. In an offline build or a fallback, a check time is retained only
for a previously confirmed copy of the same bytes.

These fields describe the compiled data. A client's separately fetched
Tier B lists have their own update history.
