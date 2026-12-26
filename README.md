# 🛰️ OpenASN: open IP to ASN and network type data

**Find which network announces an IP address and what kind of network it is, with the source behind each label.**

OpenASN maps IPv4 and IPv6 addresses to the network that announces them. Look up its autonomous system number (ASN) and see whether the evidence points to an ISP, mobile carrier, hosting provider, VPN-listed network, business, school or government agency. Where the evidence falls short, the answer is `unknown`. The files are free to download and small enough to query on your own machine. The SQLite export is about 7 MB compressed. OpenASN's own contributions are CC0, and the upstream sources keep their own terms ([ATTRIBUTION.md](ATTRIBUTION.md)).

This repository holds the dataset: the curated override files, the format specifications, the pinned upstream licences and the published builds.

| I want to | Go to |
|---|---|
| Look up an IP, ASN or network name in a browser | [openasn.com](https://openasn.com/), for example [AS15169](https://openasn.com/as/15169) |
| Check up to 100 addresses at once | [Bulk IP lookup](https://openasn.com/bulk-ip-lookup) |
| Call a JSON API without a key | [Developer guide](https://openasn.com/developers). The shared limit is 60 requests per minute per public IP |
| Download the files with their checksums | [openasn.com/data](https://openasn.com/data) or the [`latest` release](https://github.com/openasn/openasn/releases/tag/latest) |
| Run lookups locally in Ruby | [Ruby guide](https://openasn.com/developers#ruby) and [`openasn/openasn-ruby`](https://github.com/openasn/openasn-ruby) |
| Run lookups locally in Python or Node.js | [Python file for IPv4, IPv6 and lists](examples/python/) or the [Node.js SQLite recipe](https://openasn.com/developers#javascript) |
| Understand how a label is decided | [Methodology](https://openasn.com/methodology) and [Verdict taxonomy](#verdict-taxonomy) below |
| Read what the data shows | [Reports](https://openasn.com/reports) |
| Report a wrong result | [openasn.com/corrections/new](https://openasn.com/corrections/new) |

## Look up an IP with SQLite

In Bash, download the database and credits into a new directory. Check both files before opening the database. The example uses GNU `sha256sum`.

```bash
(
  set -euo pipefail
  mkdir openasn-lookup
  cd openasn-lookup
  release=https://github.com/openasn/openasn/releases/download/latest
  curl -fsSLO "$release/SHA256SUMS"
  for name in openasn.sqlite.gz ATTRIBUTION.md; do
    curl -fsSLO "$release/$name"
    awk -v file="$name" '$2 == file { print $1 "  " file; n++ } END { exit n != 1 }' SHA256SUMS | sha256sum --check -
  done
  gzip -dk openasn.sqlite.gz
  sqlite3 -readonly openasn.sqlite "SELECT asn, as_org, core_verdict, core_sources FROM (SELECT * FROM v4 WHERE start <= 134744072 ORDER BY start DESC LIMIT 1) WHERE end >= 134744072;"
)
# 15169|Google|hosting|["x4b_dc"]
```

`134744072` is `8.8.8.8` as an integer. The example result is from `2026-12-26T09:59:02Z`. The files remain in `openasn-lookup/`. Keep the credits with the data.

If a check fails, stop. The rolling release may have changed between downloads. Fetch the complete set again in a fresh directory, or use one dated tag as described [below](#what-you-get).

This query reads the core dataset only. Private and other special addresses are handled before the database is consulted, and Tor exit and privacy relay labels come from lists a client fetches separately. Both are explained under [Choosing a format](#choosing-a-format).

> [!IMPORTANT]
> **A label describes a network. It does not describe a person or a request.**
>
> - `vpn` means the address sits in a range or network that a VPN list names. The match is often a whole network. It cannot prove that a VPN is in use, that the address is an exit, what a user intends or that a request is fraudulent.
> - `hosting` means the address belongs to a network or range listed as hosting, cloud or data center space. A server, a crawler, a mail scanner, a corporate proxy or a VPN can all sit behind it.
> - `residential_isp` means an ISP network with no infrastructure signal found. It is absence of evidence. Residential proxies send traffic through real home connections and OpenASN does not detect them.
> - `relay` and `mobile` networks can carry traffic for many people. `cgnat` identifies shared address space. A match alone cannot establish that a specific connection uses carrier-grade NAT.
> - `unknown` is a normal answer when the evidence falls short.
>
> OpenASN is not a fraud engine. Use a label as one input to your own policy.

## Repositories

| Repository | Contents |
|---|---|
| [`openasn/openasn`](https://github.com/openasn/openasn) | This repository: curation, specifications, source receipts and releases |
| [`openasn/openasn-pipeline`](https://github.com/openasn/openasn-pipeline) | The compiler: fetch, licence and quality gates, pack, validate, publish. It runs on a schedule from [this repository's workflow](.github/workflows/nightly-build.yml) |
| [`openasn/openasn-ruby`](https://github.com/openasn/openasn-ruby) | The Ruby client |

## Clients

| Language | How | Status on 2026-12-26 |
|---|---|---|
| Ruby | `gem "openasn"` from RubyGems, or the source revision [openasn.com](https://openasn.com/developers#ruby) runs | RubyGems has 0.3.1. Newer features such as `OpenASN.explain` are in the source repository only. See the [client README](https://github.com/openasn/openasn-ruby#readme) |
| Python | [One offline script](examples/python/) using the standard library, including `sqlite3` ([query walkthrough](https://openasn.com/developers#python)) | No OpenASN package is published on PyPI |
| JavaScript / TypeScript | The SQLite export with the built-in `node:sqlite` module, Node.js 24 or later ([recipe](https://openasn.com/developers#javascript)) | No OpenASN package is published on npm |
| Any other language | The SQLite, CSV or MMDB export, or the native format in [FORMAT.md](FORMAT.md) | New clients are welcome |

The SQLite recipes read the core dataset. They do not fetch the separate Tor, relay, cloud or VPN provider lists, so their label can differ from the one the Ruby client or the website gives for the same address.

A client must return the same verdict for the same IP on the same bytes. That contract, the shared spot-check panel that tests it and the documented differences between clients are in [CONFORMANCE.md](CONFORMANCE.md).

## What you get

Every published build is one set of files on the [`latest` release](https://github.com/openasn/openasn/releases/tag/latest). The size examples below come from `2026-12-26T09:59:02Z`. For exact counts, read `manifest.json` from the same build as your files.

| File | What it is |
|---|---|
| `openasn-ipv4.bin` / `openasn-ipv6.bin` | Packed native artifacts, about 6 MB and 3.7 MB: the IP to ASN backbone with category, role and flag bits, plus VPN and data center range overlays. Byte spec: [FORMAT.md](FORMAT.md) |
| `openasn-orgs.bin` | Optional sidecar: ASN to organization name ("OORG", same byte spec). CC0 names only, from our sourced overrides and Wikidata. Clients work without it, and `as_org` is nil until it is downloaded |
| `asn-categories.csv` | One row per routed ASN, and per other ASN we hold a field for: org, country, category, network role and OpenASN flags (CC0). Unrouted ASNs with nothing to say have no row (see [FORMAT.md](FORMAT.md)). `org` and `country` are filled where we hold a CC0 value and empty otherwise. `country` is the ISO code of where the ASN's operator is based, not the registry country (see [D-SRC-2](DECISIONS.md)) |
| `openasn.sqlite.gz` | The same Tier A core as one SQLite database (about 7.3 MB, 45 MB unpacked): one predecessor query per lookup, classification already applied. Spec: [EXPORT_FORMATS.md](EXPORT_FORMATS.md) |
| `openasn.csv.gz` | The same records as a range CSV (about 5.4 MB, 53 MB unpacked), one row per maximal interval |
| `openasn.mmdb` | The same records as an MMDB file (about 13 MB, uncompressed) for any generic MMDB reader |
| `manifest.json` | Build ID, file sizes and SHA-256 hashes, upstream links, licenses and [source checks](FORMAT.md#source-checks) |
| `fetch-manifest.json` | The Tier B recipe (see [Legal design](#legal-design-load-bearing-do-not-weaken)) that clients execute themselves |
| `ATTRIBUTION.md` / `SHA256SUMS` | Credits and checksums |

**Download with the tag-addressed URL** `releases/download/latest/<file>`. Assets are replaced by each new build. Do NOT use `releases/latest/download/<file>`: it resolves through GitHub's "Latest" badge, not the `latest` tag, and can serve an older weekly snapshot (see DECISIONS.md D-REL-1).

**Pin a build for repeatable work.** A dated release is cut on Sundays when a build publishes (`releases/download/<vYYYY.MM.DD>/<file>`, for example `v2026.12.20`). Keep all files from the same build together and record the `build_id`. In SQLite, check it with `SELECT v FROM meta WHERE k = 'build_id';`.

**Check how old the data is.** The build is scheduled every night at 03:17 UTC, and a build that fails a gate publishes nothing. `latest` can therefore be older than a day. No build was published between late October and mid December 2026, for example ([DECISIONS.md](DECISIONS.md) D-SRC-4). Read `build_id` in `manifest.json`. For each upstream input, `fetched_at` records its last full download. A file can be unchanged for months while the publisher still confirms it on every run. When available, read `checked_at` and `cache_status` together to distinguish that case from a failed request that used a cached copy. See [source checks](FORMAT.md#source-checks) for the per-file records.

The same files are mirrored to Hugging Face at [`datasets/openasn/openasn`](https://huggingface.co/datasets/openasn/openasn), where `asn-categories.csv` is browsable in the dataset viewer.

### Choosing a format

The Tier A core is also specified as three portable representations, for consumers who would rather query SQL, import a range table or point an existing MMDB reader at a file than decode bit offsets: `openasn.sqlite.gz`, `openasn.csv.gz` and `openasn.mmdb`. Their full contract (schema, field meanings, classification profile, input policy, update protocol) is [EXPORT_FORMATS.md](EXPORT_FORMATS.md), with public conformance fixtures in [`conformance/exports/v1/`](conformance/exports/v1/) and the reasoning in [DECISIONS.md](DECISIONS.md) (D-FMT-1).

> [!NOTE]
> **All three exports are mandatory release assets.** [`export-contract.json`](export-contract.json) carries `required_mode`, the export mode every release must satisfy. It reads `all`: a build that cannot produce and validate all three exports publishes nothing, so `latest` never carries a partial set. Dated releases from `v2026.10.04` onward carry all three. Dated releases up to and including `v2026.09.13` carry the native artifacts only. Read the `manifest.json` of the release you are downloading instead of assuming an asset is there.

| Need | Recommended artifact |
|---|---|
| The Ruby client, or your own reader over byte buffers | Native OASN (`openasn-ipv4.bin` / `openasn-ipv6.bin`), optional OORG (`openasn-orgs.bin`) |
| Local SQL from any language with a SQLite driver | SQLite (`openasn.sqlite.gz`) |
| An existing generic MMDB reader | MMDB (`openasn.mmdb`) |
| Import to a warehouse or custom storage, comparing ranges between builds | Range CSV (`openasn.csv.gz`) |
| Every routed ASN, plus unrouted ASNs with at least one published field | ASN catalog CSV (`asn-categories.csv`) |

Every portable export is a projection of the same build: same inputs, same build id, same Tier A scope. None of them carries Tier B evidence, so a `core_verdict` never says `tor_exit` or `relay`. Those still come from the `fetch-manifest.json` recipe a client executes itself.

#### One query, one row

The whole SQLite integration is a predecessor lookup plus a containment check. Bind an IPv4 address as an integer, an IPv6 address as a 16-byte big-endian BLOB (table `v6`), and read the columns by name:

```sql
SELECT * FROM (
  SELECT * FROM v4 WHERE start <= :ip ORDER BY start DESC LIMIT 1
) AS candidate
WHERE end >= :ip;
```

```
asn            15169            core_verdict      hosting
as_org         Google           core_sources      ["x4b_dc"]
category       hosting          vpn_range         0
network_role   midsize_transit  datacenter_range  1
bad_asn        1                hosting_extra     0
cdn            0                vpn_provider      0
```

That row is a real lookup of `8.8.8.8` in the build of 2026-12-26. The verdict is `hosting`, but `hosting_extra` is `0` and `cdn` is `0`. The data center range overlay decided it, which is what `core_sources` says. `bad_asn` is `1` and did **not** decide anything.

Three things that are easy to get wrong here, and that the conformance fixtures check:

- **`asn IS NULL` is a hit, not a miss.** The contract allows a range that the data center or VPN overlay covers with no routed base row behind it. Such a row is a real record with a real verdict: org, category and role are null while the range flags still apply. The build of 2026-12-26 contains no such row, and a consumer must still handle one. Do not infer presence from truthiness either: `0` is a valid ASN value, and `if ($asn)` is false for it in most languages.
- **`vpn_range` and `datacenter_range` are range overlays, independent of the ASN-level `vpn_provider` and `hosting_extra` bits.** An address can be `vpn` with `vpn_provider = 0`, and `hosting` with `hosting_extra = 0`. The bits are corroborating evidence, not the verdict. `core_verdict` is the verdict and `core_sources` says which rule won.
- **`bad_asn` is a hosting signal, never an abuse score.** It means the ASN is on a public list of hosting, cloud and colocation networks. As the row above shows, it is often set on entirely ordinary infrastructure. It must not be shown to a person as "bad" or "malicious".

For an end-to-end lookup, use the [Python example](examples/python/). It verifies the download, handles both families, applies [lookup policy 1](EXPORT_FORMATS.md#72-special-ranges) before querying and separates a missing route from a matched row without an ASN. A bare `SELECT` can miss that distinction. For instance, `10.0.0.1` gets `private` even though the query returns no row. The [developer guide](https://openasn.com/developers#python) also has Python and Node.js query examples.

## Verdict taxonomy

Clients classify with a strict precedence ladder. Special ranges are answered first. Relay and Tor lists come next, then VPN, enterprise gateway, hosting, mobile and the ASN category.

`residential_isp` · `mobile` · `business` · `hosting` · `vpn` · `tor_exit` · `relay` · `enterprise_gateway` · `education` · `government` · `cgnat` · `private` · `unknown`

What each one says, and how far it reaches:

| Verdict | It means | It does not mean |
|---|---|---|
| `vpn` | The address is inside a range or network named by a VPN list: the VPN range overlay, a curated VPN network (`vpn_provider`) or, in a client, a provider's published server list | That a VPN is in use, that the address is an exit, or anything about intent. In the `2026-12-26T09:59:02Z` build, the IPv4 overlay covers 22 ASNs. Two hosting networks, M247 (AS9009) and DataCamp (AS212238), account for about 85% of those addresses. A miss is not evidence of "no VPN" |
| `hosting` | The address is in a data center range, or its ASN is on a hosting list or carries the upstream `hosting` category | That the traffic is automated. In the same build, 55% of IPv4 `hosting` ranges cover 26% of the IPv4 addresses with that label and rely on the upstream category alone (`core_sources` is `["asn_category"]`). ISPs and research networks that sell hosting can also have that category |
| `tor_exit` | The address is on the Tor Project's exit list as fetched by the client | That the list is current. Exits change within hours, so check the fetch time |
| `relay` | The address is in a published privacy relay egress range (iCloud Private Relay) | A reason to block. Many subscribers share each address |
| `enterprise_gateway` | The network or range belongs to a secure web gateway vendor such as Zscaler | A server. Whole offices and schools share these addresses |
| `residential_isp` | An ISP network with no infrastructure signal | A home user. Residential proxies are not detected |
| `mobile` | A dedicated mobile carrier network | One person per address. Carriers share addresses widely |
| `cgnat` / `private` | RFC 6598 shared space or other special-purpose space | A network label. If you see these on public traffic, check your proxy configuration |
| `business` / `education` / `government` | The upstream ASN category, after our corrections | A statement about who is using the address |
| `unknown` | The evidence falls short: pure tier-1 backbone space, an ASN with no category, or unannounced space | An error |

Design notes behind the ladder:

- **`relay` and `enterprise_gateway` are separate verdicts, never folded into `vpn` or `hosting`.** iCloud Private Relay egress sits inside CDN address space that the base data labels hosting, and Zscaler or iboss egress carries entire companies and school districts. Misfiling either blocks ordinary users.
- **Check both range flags.** The VPN rule wins when both match. OpenASN expands X4BNet's curated inputs against the routing backbone ([D-SRC-4](DECISIONS.md)). In the `2026-12-26T09:59:02Z` build, 99.99% of IPv4 addresses in the VPN range overlay also appear in the data center overlay. This percentage counts addresses, not users or activity.
- **Pure tier-1 backbone space classifies `unknown` on purpose** (Cogent, Lumen, Arelion and similar). "We can't tell" beats a confident wrong answer. Four consumer ISPs that also run tier-1 backbones (AT&T, Verizon, Deutsche Telekom, Liberty Global) are confirmed as eyeball networks by curation. Full reasoning: [DECISIONS.md](DECISIONS.md) D-IMPL-1.
- **`unknown` is a deliberate answer.** The raw category and role stay visible next to it, so you choose the policy.
- **The enum is a cross-language contract and it is append-only.** Verdicts are never removed, renamed or redefined. Additions arrive through client releases, never through data refreshes: artifacts carry ranges and flag bits, and clients compile the verdict mapping. Every OpenASN client must document the same guarantee ([details](DECISIONS.md), D-IMPL-6). The portable exports do materialize a verdict into the data, which is why they carry a frozen, separately versioned profile name and a strictly smaller vocabulary of nine values ([D-FMT-1](DECISIONS.md)).

## Architecture: the three tiers

```
Tier A (this repo, in the artifact)      Tier B (your server fetches directly)
─────────────────────────────────       ─────────────────────────────────────
RouteViews RIBs  (CC BY)¹   backbone     Apple Private Relay egress → :relay
ipverse as-metadata (CC0)   categories   Tor Project exits          → :tor_exit
ipverse as-ip-blocks(CC0)   prefixes     AWS/GCP/Azure/OCI/DO/…     → :hosting+provider
X4BNet lists_vpn    (MIT)   vpn/dc       Proton/Mullvad/IVPN/PIA…   → :vpn+provider
bad-asn-list        (MIT)   hosting      Cloudflare ranges          → context flag
Wikidata            (CC0)   names/cntry  Zscaler egress             → :enterprise_gateway
data/overrides/     (CC0)   our layer    Nord/VPN Gate              → opt-in :vpn+provider
                                         ipverse WHOIS org names    → as_org (fetched locally)
                                         ipverse registry countries → as_country (fetched locally)
```

**Tier A** sources carry explicit redistribution rights and are compiled into the published artifacts. ¹The one exception to "we compile their data" is the backbone: we compile no RouteViews file, only the prefix to origin-ASN facts our own code recomputes from their BGP RIB dumps, with the attribution their terms ask for ([ATTRIBUTION.md](ATTRIBUTION.md), and rule 1 below).

**Tier B** sources either may not be republished or move too fast for a daily file (Tor exits change within hours). We publish the *recipe* (`fetch-manifest.json`: URL, parser id, cadence, failure policy) and a client pulls each list from its original publisher at run time. The file holds 83 recipes at this commit. Which ones run by default is the client's decision, documented in the [Ruby client README](https://github.com/openasn/openasn-ruby#readme).

**Tier C** (bring your own MaxMind or IP2Location database) is planned and not built. It would never touch this pipeline.

The short version of why other sources were rejected (PeeringDB's acceptable use policy, GPL lists, ShareAlike databases, aggregator repackaging) is the [Legal design](#legal-design-load-bearing-do-not-weaken) section. The per-source record is [PROVIDER_SOURCES.md](PROVIDER_SOURCES.md) and [DECISIONS.md](DECISIONS.md).

**Planned, not published.** A second, extended per-ASN record (organization, ownership, brands, services, jurisdiction) is described in [DECISIONS.md](DECISIONS.md) D-DATA-1. It would be licensed per its inputs (CC BY-SA 4.0 by default), published separately with its own LICENSE and ATTRIBUTION, and never mixed into the core or used to relicense it. The core, meaning the artifacts and `data/overrides/`, stays CC0 forever.

## Reading OpenASN labels correctly

The client-facing `verdict` is the product contract. The raw ASN labels are context.

| Field | Meaning | Example |
|---|---|---|
| `verdict` | The application-level answer emitted by a client (`residential_isp`, `hosting`, `vpn`, ...) | DIGI Spain home broadband → `residential_isp` |
| `category` | Upstream ASN category compiled into the artifact (`isp`, `hosting`, `business`, ...) | DIGI Spain → `isp`. Amazon → `hosting` |
| `network_role` | Upstream routing role (`access_provider`, `midsize_transit`, `tier1_transit`, ...) | Telefónica retail → `access_provider`. Cogent backbone → `tier1_transit` |
| `openasn_flags` | Extra OpenASN bits such as `bad_asn`, `vpn_provider`, `mobile_carrier`, `enterprise_gw`, `cdn`, `hosting_extra` | Microsoft and Amazon ASNs carry `bad_asn` as hosting corroboration |
| `sources` | The client's explanation of which rule won | `x4b_dc`, `asn_category`, `aws`, `asn_bad_asn` |

`bad_asn` is unfortunately named upstream. It means membership in `brianhama/bad-asn-list`, a curated MIT-licensed list of hosting, cloud and colocation ASNs. In OpenASN it is an infrastructure signal. It does not mean the ASN is malicious, unsafe or block-worthy by itself.

`category=isp` and `verdict=residential_isp` are intentionally different words. The category describes the ASN. The verdict is the application-facing label after the precedence rules. A real ISP can still be `unknown` if it is pure tier-1 backbone space, and a hosting ASN becomes `vpn` when a VPN list names its range or network.

## Provider lists

The core answers "access network or infrastructure" first. Provider attribution ("this hosting IP is AWS", "this address is on Mullvad's server list") comes from Tier B recipes. The public source ledger is [PROVIDER_SOURCES.md](PROVIDER_SOURCES.md), and the provider and operator dossiers are in [VPN_PROVIDER_DOSSIERS.md](VPN_PROVIDER_DOSSIERS.md). The rules for adding a recipe are stricter than "can we fetch it":

- **Exact IP hits may set `provider`.** When the IP you look up is itself in a first-party or licence-clean list, the result can carry `provider: "Mullvad"` or `provider: "IVPN"`. A hit identifies a list entry. Some entries come from a third party, such as the [tn3w collection](https://github.com/tn3w/ProtonVPN-IPs) used for ProtonVPN. Several recipes read the server or entry addresses that clients connect to (Mullvad's `ipv4_addr_in`/`ipv6_addr_in`, AirVPN's entry IPs, PrivadoVPN's and OVPN's server lists). The fields they read do not say whether traffic leaves from the same address, and we have not verified it. So the exit IP your server observes can be missing from a provider's list, and a miss is never evidence of "not a VPN". Each recipe's `notes` in [fetch-manifest.json](fetch-manifest.json) names the field it reads.
- **Nearby-prefix inference is context only.** Seeing an IP in the same `/24` as listed Mullvad relays is useful analyst context, but it must not silently become a provider verdict.
- **Tier A still requires redistribution rights.** Most provider lists belong in Tier B recipes, where clients fetch from the original publisher.
- **Every source needs parser tests, live smoke fixtures, a cadence, keep-stale behaviour and a legal note.**

Recipes in `fetch-manifest.json` at this commit:

- **Exact-IP VPN lists marked on by default (12):** ProtonVPN, Mullvad (also Mozilla VPN infrastructure), IVPN, Private Internet Access, AirVPN, Windscribe, PrivadoVPN, RiseupVPN, WLVPN (the WLVPN/IPVanish white-label infrastructure), WorldVPN, OVPN and Anonine.
- **Opt-in exact-IP lists:** NordVPN (a large API response) and VPN Gate (volunteer relays).
- **Opt-in lists built by resolving provider-published hostnames:** Surfshark, IPVanish, PrivateVPN, PureVPN, TorGuard, FastestVPN, TunnelBear, StrongVPN, VyprVPN, Giganews VyprVPN, SlickVPN, AzireVPN, VPN.AC, Trust.Zone, Cryptostorm, VPNBook and FreeVPN.us. DNS answers vary by resolver and location, which is why these are off by default.
- **Not VPN:** Apple Private Relay stays `relay`. Cloudflare and Fastly ranges are context flags and never change a verdict.

The ledgers also record services we examined and did not add, with the reason. Examples include ExpressVPN, CyberGhost, Opera VPN, Cloudflare WARP, Hola VPN and Tailscale. Those negative findings are deliberate documentation. Peer-to-peer and residential services matter most there, because labelling real home connections as provider-operated `vpn` addresses would be worse than missing them. The standard is source quality first, provider coverage second.

## Legal design (load-bearing, do not weaken)

1. **The published artifact contains only data whose exact redistributed form carries explicit rights** (PDDL, CC0, or MIT explicitly covering output) **or uncopyrightable facts that our own code recomputes from a primary source whose terms require nothing beyond attribution.** The second arm exists for one input today: prefix to origin-ASN facts derived by `tools/rib2origin` from RouteViews BGP RIB dumps, credited in [ATTRIBUTION.md](ATTRIBUTION.md) in RouteViews' own words ([D-SRC-2 (backbone)](DECISIONS.md)). It admits facts, never a copy of anyone's files or tables, and never a source whose terms add anything beyond attribution (non-commercial, ShareAlike, no-derivatives, usage caps) or that is protected by a database right we would need permission for: **RIPE RIS stays excluded** (EU sui generis database right plus RIPE NCC's own terms). A builder repo's licence does not sanitize the third-party data it aggregates. Aggregators are excluded no matter how convenient. That holds for a single field too: ipverse's CC0 covers its categories, but its organization names and country codes come from the RIRs' registry records, so they are Tier B recipes and never ship ([D-SRC-2](DECISIONS.md)).
2. **Fetch Tier B lists directly.** The distribution carries a recipe for each list. Your client downloads it from its publisher. The hosted OpenASN service runs its own client for lookups and keeps these list contents out of the public dataset.
3. **ShareAlike never enters the composite** (it would relicense everything).
4. **Every upstream licence file is SHA-256-pinned** (`data/licenses/`). The build fails if any licence text changes. Licences have changed under projects before (MaxMind, December 2019, and X4BNet in October 2026, see D-SRC-4).
5. Our outputs: **pipeline code MIT** ([LICENSE-CODE](LICENSE-CODE)), **data and overrides CC0, forever** ([LICENSE-DATA](LICENSE-DATA)). The open data is the contract: any future commercial offering must build *around* it, never by closing it.

## Data quality gates (every build)

A build that fails a gate publishes nothing, and the previous release stays in place.

- **License pin gate.** A change to a pinned license stops the build. The scheduled workflow opens or updates an issue on failure.
- **Cross-check gate.** The build checks ipverse hosting coverage against the union of X4BNet's data center ASNs and bad-asn-list. The coverage floor is 60% and the minimum hosting count is 10,000 ASNs.
- **Record counts.** A change above 5% raises a warning. A layer count that changes by more than 20% in either direction triggers the drift check below.
- **Drift policy.** Hosting metrics have separate limits, with drops above 10% or increases above 20% triggering the check. The pipeline compares the previous build with weekly snapshots. A return to within 5% of a recent weekly baseline can count as a recovery. A maintainer can acknowledge a verified change with a reason that the manifest retains. See [D-GATE-1](DECISIONS.md) for all thresholds, slow declines and baseline handling.
- **Round-trip gate.** Artifacts are reparsed and sample records re-found with the same binary search clients use.
- **Spot checks.** Gate G5 tests the 91 core examples in [spotchecks.yml](spotchecks.yml), including the exact winning rule on 76. Clients also run 16 examples with controlled provider lists. The [107 cases](CONFORMANCE.md) detect regressions. They do not measure accuracy across the internet.
- **Release checks.** Independent readers reopen the CSV, SQLite and MMDB exports. Gate G7 checks the candidate's file inventory, hashes, source records and compatibility with older readers before upload.

These gates catch breakage and sudden shifts. They do not make the labels complete or correct for every address.

## The overrides layer (`data/overrides/`)

Our owned, CC0 curation: the classes upstream metadata lacks (`vpn_provider`, `mobile_carrier`, `enterprise_gateway`, `cdn`), extra hosting coverage, eyeball confirmations, per-ASN corrections, and the published organization names and countries (`org_names.txt`, `asn_country.txt`, each line sourced to a first-party or CC0 page, never to WHOIS or RIR stats). Ground rules:

- **Every line carries a source comment** (`AS9009  # M247 … src: <url> (date)`). The build *fails* on unsourced lines.
- Candidate lines are generated from data (`rake overrides:candidates` in the [pipeline repository](https://github.com/openasn/openasn-pipeline)), and a person reviews each line before it enters a file. Unreviewed bulk imports are not accepted. Every PR here gets format feedback from [`scripts/lint_overrides.rb`](scripts/lint_overrides.rb), which you can run locally with `ruby scripts/lint_overrides.rb`.
- Prefer false negatives. A missed VPN ASN costs a little recall, and a mislabelled eyeball ISP hurts real users. When unsure, leave it out or write a `corrections.yml` entry with category `none`.
- Genuine upstream errors should also be reported to [ipverse/as-metadata](https://github.com/ipverse/as-metadata), so the data is fixed at the source.

### Reporting a wrong result

- **Quickest:** use [openasn.com/corrections/new](https://openasn.com/corrections/new). Start with the IP that gave the wrong result and add a source we can check. Reviewed decisions are published at [openasn.com/corrections](https://openasn.com/corrections) without the submitted IP, contact details or notes.
- **With a fix in hand:** open a pull request with one sourced line. The whole flow (evidence URL, one line, lint, PR), the curation bar for each file and what we do not accept are in [CONTRIBUTING.md](CONTRIBUTING.md).
- **Evidence but no line:** open a [data correction issue](https://github.com/openasn/openasn/issues/new?template=data-correction.yml).

A correction changes OpenASN only. If a website blocked you, that site applied its own rules and only it can change them. Security reports have their own private channel ([SECURITY.md](SECURITY.md)). A wrong verdict is a data error, not a vulnerability.

## What this can and cannot tell you

**Can:** name the network that announces an address in the routing snapshot the build used. Report whether that address or network appears on the hosting, VPN, Tor, relay and gateway lists the build or the client holds. Give the network's category (ISP, mobile carrier, business, education, government). Show which rule and which source produced each label, with the source's fetch time.

**Cannot:**

- Tell you who sent a request, or whether a person or a program sent it.
- Prove that a VPN or proxy is in use, or that one is not. Lists are incomplete and providers move.
- Detect residential proxies, which relay traffic through real home connections.
- Prove that an address is "safe".
- Classify address space nobody announces in BGP. The backbone is the origin ASN as RouteViews' peers see it. An allocated but unannounced block returns `unknown`, and a prefix seen by only one RouteViews peer AS is treated the same way.
- Keep up with changes faster than the build schedule plus your client's own list refresh.
- Give IPv6 the same range coverage as IPv4. The VPN and data center range overlays are IPv4 only in current builds, so IPv6 relies on ASN-level flags and has lower coverage.
- Locate a person or a device. `country` is where the operator is based.

**Poor fit:** banks, crypto exchanges, KYC flows and marketplaces with high chargeback rates need behavioural signals this data does not contain. There OpenASN is at most a first filter.

## Privacy of lookups

A lookup against the downloaded files makes no network request, so the addresses you check stay on your machine. A client that refreshes Tier B lists contacts each list's publisher from your server, and those requests carry no looked-up address. The website and the API are different: there the address you submit reaches our server. What happens to it is described in the [methodology](https://openasn.com/methodology#lookups).

## Building the dataset yourself

The compiler lives in [`openasn/openasn-pipeline`](https://github.com/openasn/openasn-pipeline) (MIT). For a full build use Ruby 3.4, Python 3.12 with SQLite, Go (see [go.mod](https://github.com/openasn/openasn-pipeline/blob/main/tools/mmdbwriter/go.mod)) and enough room for the RouteViews downloads and intermediate files. Clone both repositories side by side.

```bash
git clone https://github.com/openasn/openasn
git clone https://github.com/openasn/openasn-pipeline
cd openasn-pipeline
PUBLISH=0 OPENASN_EXPORTS=all ruby pipeline/run.rb   # build and validate in build/dist/
rake 'lookup[8.8.8.8]'         # classify an IP against your build
```

The scheduled build runs from [this repository's workflow](.github/workflows/nightly-build.yml) at 03:17 UTC and publishes to the rolling `latest` release when every gate passes. PRs to this repository get data lint from `scripts/lint_overrides.rb`, which uses only the Ruby standard library.

## Related projects

OpenASN depends on the work of others: [RouteViews](https://www.routeviews.org/) (BGP RIB archives, CC BY 4.0, University of Oregon, from which our IP to ASN backbone is recomputed), [ipverse/as-metadata](https://github.com/ipverse/as-metadata) (CC0 ASN categories), [X4BNet/lists_vpn](https://github.com/X4BNet/lists_vpn) (MIT hand-curated VPN and data center ASN lists) and [brianhama/bad-asn-list](https://github.com/brianhama/bad-asn-list) (MIT hosting ASNs). If OpenASN is useful to you, star them too and send corrections upstream. Earlier releases used [sapics/ip-location-db](https://github.com/sapics/ip-location-db) (PDDL) as the backbone. Thank you, sapics.

*This product utilizes data provided by RouteViews (www.routeviews.org). Use of this data is subject to the CC BY 4.0 license.*

[![Powered by RouteViews](https://assets.routeviews.org/logos/png/transparent-background/routeviews-powered-by-black_transparent_SMALL.png)](https://www.routeviews.org/)

## License

Code: [MIT](LICENSE-CODE). Data (artifacts and `data/overrides/`): [CC0 1.0](LICENSE-DATA). Attribution for MIT- and CC BY-licensed inputs ships in every release ([ATTRIBUTION.md](ATTRIBUTION.md)). Keep that file with any copy of the data you redistribute.
