# Conformance

A lookup should give the **same verdict and ordered evidence for the same
address, release bytes and overlay inputs** in each OpenASN client.
[`spotchecks.yml`](spotchecks.yml) makes that contract testable.
Compare clients with the same configuration. A website with optional lists
enabled can legitimately give a different answer from the core SQLite file.

## The panel

The panel on 2026-12-26 has 107 examples.

- **91 core rows** use the compiled artifacts with all client-side lists
  disabled. The pipeline checks them at gate G5 on every build.
- **16 rows marked `context: gem`** exercise client-side behavior. The
  historical name applies to every client. Tests use small fixtures for
  relay, Tor, VPN provider, cloud and context signals. G5 skips these rows
  because provider lists are fetched separately from the release.

### Row fields

| Field | Check |
|---|---|
| `ip` | Query one address. |
| `expect` | Require this [verdict](README.md#verdict-taxonomy). |
| `rule` | When present, G5 requires this winning pipeline rule. |
| `gem_sources` | Clients require the exact ordered list of winning sources on all 107 rows. |
| `asn` | If present, require this announcing ASN. |
| `tier_b` | Require this client-side source to appear in the winner. |
| `provider` | Check the named provider when specified. |
| `context_flags` | Check the expected context separately. These flags never decide the verdict. |
| `context` | `gem` selects the client-only fixture set. |
| `note` | The reason for keeping this example. |

### Why `rule` and `gem_sources` are two fields

The pipeline validator and the clients name three rules differently, and the
clients return a list where the pipeline returns one symbol:

| situation | pipeline `rule` | client `sources` |
|---|---|---|
| mobile carrier ASN | `asn_mobile` | `[asn_mobile_carrier]` |
| routed ASN with no category | `no_category` | `[asn_no_category]` |
| hosting from a curated flag | `asn_category` | `[asn_bad_asn]` / `[asn_hosting_extra]` / `[asn_cdn]`, plus `asn_category` when the ASN's own category is `hosting` |

For other winners, clients retain the published rule names. A list can
contain multiple signals. Match the list in its emitted order, including
any category that accompanies a hosting flag. A membership test can miss an
extra signal or a change of precedence. See [D-IMPL-6](DECISIONS.md).

### When G5 checks the winning rule

G5 requires the exact rule on 76 of the 91 core rows. On the other 15,
the verdict and any supplied ASN still have to match. For example, a
network can continue to be hosting as the list that supplies the evidence
changes. Some cases intentionally fix the path too. The Hostodo probe
checks that the hosting override wins. The Host Europe probe checks that
an earlier rule takes precedence. Clients still check the exact ordered
`gem_sources` on both kinds of row.

## Running the panel

For the pipeline, run this from its checkout with a populated upstream
cache. It builds from those inputs and runs G5. It does not publish.

```bash
PUBLISH=0 OFFLINE=1 OPENASN_DATA_REPO=/path/to/openasn ruby pipeline/run.rb
```

To compare clients, put `manifest.json`, `openasn-ipv4.bin`,
`openasn-ipv6.bin` and optionally `openasn-orgs.bin` from **one release**
in a directory. Use the same panel file for all clients. From each source
checkout, with its development dependencies installed, run the matching
command. The Ruby harness is in the
[client repository](https://github.com/openasn/openasn-ruby). The Python
and JavaScript commands are for maintainers with those source checkouts.

```bash
export OPENASN_CONFORMANCE_DIR=/path/to/release
export OPENASN_CONFORMANCE_PANEL=/path/to/openasn/spotchecks.yml

# Ruby
bundle exec rake conformance

# Python
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_spotchecks*.py' -v

# JavaScript
npm run build
node --test test/spotchecks.test.mjs test/spotchecksTierB.test.mjs
```

Keep a vendored panel byte-for-byte identical to the one it came from.
Report the build ID, panel digest, client revision and row counts with the
result. If a client cannot implement a rule yet, report the skipped probes
explicitly and keep their original expectations.

### Match the panel to the data

On 2026-12-26 the Ruby, Python and JavaScript clients passed all 107 probes
on both `2026-12-26T05:19:11Z` and `2026-12-26T09:59:02Z`. The panel at
[`9c75ee41`](https://github.com/openasn/openasn/blob/9c75ee41cb5ba45bd04394ea385022f1e46b3d52/spotchecks.yml)
has SHA-256 `6d016efc6016a41bf1730802d1b94c582259af69ffc0af988235a6f37f4aaea9`.

The Python and JavaScript default fixtures pair October 2 data with an
older 98-row panel (82 core, 16 client-only). Testing that older data with
the December panel produced the same six differences in all three clients.
Five probes changed between hosting and residential ISP. The origin of
`240c:ca0d::10` differed between AS4538 and AS24363. When all clients
disagree with a newer panel in the same way, check the release date and
routing changes before touching the rules.

## Client behavior

- **Startup.** Ruby includes a fallback dataset. The Python and JavaScript
  clients require a local dataset and explain how to obtain it when missing.
- **Result keys.** JavaScript exposes camelCase accessors and serializes
  snake_case field names for comparison with the other clients.
- **Single addresses.** The current client sources reject CIDR input to
  `lookup`. RubyGems 0.3.1 accepts a mask and can silently classify the
  network address instead. Parsing a provider list is a separate operation.
  There, normalize `1.2.3.4/24` to `1.2.3.0/24`.
- **IPv4-mapped IPv6.** A lookup of `::ffff:1.2.3.4` uses the IPv4 path.
  A provider token in the same form parses as IPv6 and is clipped by the
  `::ffff:0:0/96` filter. Keep those behaviors coordinated if the filter
  ever changes.
- **Zones and brackets.** Pass a bare address string to `lookup`, including
  for IPv4-mapped inputs. Omit surrounding brackets and any `%` zone suffix.
  Some SDK parsers accept these forms and others reject them. The
  [offline helper](examples/python/) follows the stricter
  [policy 1 contract](EXPORT_FORMATS.md#71-input-parsing).

## Tier B sources are untrusted input

Follow redirects only to HTTP or HTTPS at each hop. Reject other schemes.
A provider file can describe ranges outside its own network. For example,
the [Vultr geofeed](https://geofeed.constant.com/) included documentation
networks and `2002::/16` in the 2026-09-12 audit.

All three clients share a **28-prefix exclusion table**. Keep the table in
sync, including its deliberate tradeoffs. It is an OpenASN policy. Some
broad exclusions such as `2001::/23` also cover narrower globally reachable
exceptions. The table leaves the well-known NAT64 prefix `64:ff9b::/96`
available and excludes `64:ff9b:1::/48`. See
[the Ruby implementation](https://github.com/openasn/openasn-ruby/blob/ec01a2d0c9ad68cdc34470661bc505edea90bb65/lib/openasn/tier_b.rb#L35-L95)
for the full list and rationale.

- Subtract the excluded intervals from a provider range, retaining the
  remainder. Clipping `192.0.0.0/22` leaves `192.0.1.0/24` and
  `192.0.3.0/24`. Record each clipped range once with its source ID.
- If filtering removes the entire list, keep the last good overlay. Never
  replace it with an empty file.
- Test filtering separately. The client fixtures exercise precedence and
  cannot establish that real provider downloads were filtered identically.

## Keeping the panel honest

When a row fails, reproduce the lookup on the named release, inspect the
winning sources and compare the underlying route and curation. Fix a
classifier defect or explain the evidence for a changed expectation in a
reviewed pull request. Never bulk-edit the panel to get a green build.

The September 2026 panel selected a point ten addresses inside each
network's largest announcement to avoid prefix edges. Its original expected
values were read from actual classifications. Even a carefully chosen
address can move to another network.
