"""Run with  python3 -m unittest -v  from this directory. Standard library only.

Set OPENASN_DIST to a directory holding manifest.json and openasn.sqlite.gz
from one build to add the real-data checks.
"""
from contextlib import ExitStack
import gzip
import hashlib
import io
import ipaddress
import json
import os
import pathlib
import shutil
import sqlite3
import tempfile
import unittest

import offline_lookup as ol

COLS = ("start, end, asn, as_org, category, network_role, " + ", ".join(ol.SIGNALS)
        + ", core_verdict, core_sources")


def v4(text):
    return int(ipaddress.ip_address(text))


def v6(text):
    return ipaddress.ip_address(text).packed


def row(start, end, asn, org, verdict, **flags):
    return (start, end, asn, org, "hosting" if asn else None, None,
            *[flags.get(name, 0) for name in ol.SIGNALS], verdict, json.dumps([verdict]))


ROWS4 = [row(v4("1.0.0.0"), v4("1.0.0.255"), 64500, "Example Net", "hosting"),
         row(v4("1.0.2.0"), v4("1.0.2.255"), None, None, "vpn", vpn_range=1),
         row(v4("1.0.3.0"), v4("1.0.3.0"), 0, None, "unknown")]
ROWS6 = [row(v6("2001:db8::"), v6("2001:db8::ffff"), 64501, "Example Six", "hosting"),
         row(v6("2001:db8:1:ffff:ffff:ffff:ffff:fff0"), v6("2001:db8:1:ffff:ffff:ffff:ffff:fffe"),
             64502, None, "business")]


def build(folder, meta=None, tamper=None):
    """Write a synthetic release (manifest, gzip) and return their paths."""
    plain = os.path.join(folder, "plain.sqlite")
    db = sqlite3.connect(plain)
    db.execute("CREATE TABLE meta (k TEXT PRIMARY KEY NOT NULL, v TEXT NOT NULL) WITHOUT ROWID")
    body = COLS.replace("start,", "").replace(", ", " , ")
    db.execute(f"CREATE TABLE v4 (start INTEGER PRIMARY KEY, {body})")
    db.execute(f"CREATE TABLE v6 (start BLOB PRIMARY KEY NOT NULL, {body}) WITHOUT ROWID")
    marks = ",".join("?" * 16)
    db.executemany(f"INSERT INTO v4 ({COLS}) VALUES ({marks})", ROWS4)
    db.executemany(f"INSERT INTO v6 ({COLS}) VALUES ({marks})", ROWS6)
    values = dict(ol.SUPPORTED, build_id="2026-01-01T00:00:00Z",
                  license="CC0-1.0", attribution="# Attribution\nsynthetic")
    values.update(meta or {})
    db.executemany("INSERT INTO meta VALUES (?, ?)", values.items())
    db.commit()
    db.close()
    data = pathlib.Path(plain).read_bytes()
    os.unlink(plain)
    packed = gzip.compress(data, mtime=0)
    export = dict(ol.SUPPORTED, records_by_family={"ipv4": len(ROWS4), "ipv6": len(ROWS6)},
                  uncompressed={"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {"build_id": "2026-01-01T00:00:00Z", "files": [
        {"name": ol.ASSET, "bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest(),
         "export": export}]}
    if tamper:
        packed = tamper(manifest, packed) or packed
    paths = os.path.join(folder, "manifest.json"), os.path.join(folder, ol.ASSET)
    pathlib.Path(paths[0]).write_text(json.dumps(manifest))
    pathlib.Path(paths[1]).write_bytes(packed)
    return paths


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(dir=os.environ.get("OPENASN_TEST_TMP"))
        self.addCleanup(shutil.rmtree, self.folder)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)

    def answers(self, *texts):
        db, meta = self.stack.enter_context(ol.open_verified(*build(self.folder)))
        return [ol.lookup(db, meta, text) for text in texts]

    def refused(self, pattern, **kwargs):
        with self.assertRaisesRegex(ol.Refused, pattern):
            self.stack.enter_context(ol.open_verified(*build(self.folder, **kwargs)))

    def test_ipv4_edges_and_gaps(self):
        got = self.answers("1.0.0.0", "1.0.0.255", "0.255.255.255", "1.0.1.0", "1.0.1.255",
                           "223.255.255.255")
        self.assertEqual([a["lookup_status"] for a in got],
                         ["matched", "matched", "special", "unrouted", "unrouted", "unrouted"])
        self.assertEqual((got[0]["asn"], got[0]["as_org"], got[0]["verdict"]),
                         (64500, "Example Net", "hosting"))
        self.assertEqual((got[3]["asn"], got[3]["verdict"], got[3]["sources"]),
                         (None, "unknown", ["unrouted"]))

    def test_null_asn_and_as0_stay_distinct(self):
        listed, zero = self.answers("1.0.2.7", "1.0.3.0")
        self.assertEqual((listed["asn"], listed["verdict"], [k for k, v in listed["signals"].items() if v]),
                         (None, "vpn", ["vpn_range"]))
        self.assertEqual((zero["asn"], zero["lookup_status"]), (0, "matched"))

    def test_ipv6_edges_use_all_128_bits(self):
        got = self.answers("2001:db8::", "2001:db8::ffff", "2001:db8::1:0",
                           "2001:db8:1:ffff:ffff:ffff:ffff:ffef",
                           "2001:db8:1:ffff:ffff:ffff:ffff:fff0",
                           "2001:db8:1:ffff:ffff:ffff:ffff:fffe",
                           "2001:db8:1:ffff:ffff:ffff:ffff:ffff", "2001:DB8:0:0::1")
        self.assertEqual([a["asn"] for a in got],
                         [64501, 64501, None, None, 64502, 64502, None, 64501])

    def test_special_ranges_and_mapped_ipv4(self):
        got = self.answers("10.1.2.3", "100.64.0.1", "100.128.0.0", "::1", "fd00::1", "fe80::1",
                           "::ffff:1.0.0.9", "::ffff:192.168.0.1", "255.255.255.255")
        self.assertEqual([(a["lookup_status"], a["verdict"]) for a in got], [
            ("special", "private"), ("special", "cgnat"), ("unrouted", "unknown"),
            ("special", "private"), ("special", "private"), ("special", "private"),
            ("matched", "hosting"), ("special", "private"), ("special", "private")])

    def test_invalid_input_raises(self):
        db, meta = self.stack.enter_context(ol.open_verified(*build(self.folder)))
        for text in ("", "1.2.3", "01.2.3.4", "1.2.3.4/32", " 1.2.3.4", "example.com",
                     "[::1]", "fe80::1%eth0", "1.2.3.256", "1.2.3.4:80", "::ffff:01.2.3.4",
                     "::ffff:1.2.3.999", "١.2.3.4", "1.2.3.4\n", 16909060, None):
            with self.subTest(text=text), self.assertRaises(ValueError):
                ol.lookup(db, meta, text)

    def test_altered_download_is_refused(self):
        self.refused("size and SHA-256", tamper=lambda m, p: p[:-9] + b"X" + p[-8:])

    def test_truncated_download_is_refused(self):
        self.refused("size and SHA-256", tamper=lambda m, p: p[:-20])

    def _resign(self, change):
        def tamper(manifest, packed):
            packed = change(packed)
            manifest["files"][0].update(bytes=len(packed),
                                        sha256=hashlib.sha256(packed).hexdigest())
            return packed
        return tamper

    def test_trailing_bytes_and_second_member_are_refused(self):
        self.refused("does not decode", tamper=self._resign(lambda p: p + b"\0"))
        self.refused("does not decode", tamper=self._resign(lambda p: p + gzip.compress(b"x")))

    def test_wrong_decoded_content_and_bad_gzip_are_refused(self):
        self.refused("does not decode", tamper=self._resign(lambda p: gzip.compress(b"nope")))
        self.refused("gzip", tamper=self._resign(lambda p: b"not gzip at all"))

    def test_unsupported_contract_is_refused(self):
        def bump(manifest, packed):
            manifest["files"][0]["export"]["lookup_policy_version"] = "2"
        self.refused("lookup_policy_version", tamper=bump)
        self.refused("database scope", meta={"scope": "other"})
        self.refused("missing its attribution", meta={"attribution": ""})
        self.refused("database schema_version", meta={"schema_version": "2"})
        self.refused("database build_id", meta={"build_id": "2025-01-01T00:00:00Z"})

    def test_row_count_and_manifest_shape_are_checked(self):
        def fewer(manifest, packed):
            manifest["files"][0]["export"]["records_by_family"]["ipv6"] = 1
        self.refused("row counts", tamper=fewer)
        self.refused("not a manifest", tamper=lambda m, p: m.update(files=[]))

    def test_independent_readers_leave_existing_files_alone(self):
        manifest, packed = build(self.folder)
        target = pathlib.Path(self.folder, "openasn.sqlite")
        target.write_bytes(b"existing file")
        before = set(target.parent.iterdir())
        with ol.open_verified(manifest, packed) as (db, meta):
            with ol.open_verified(manifest, packed) as (second, _):
                self.assertNotEqual(db.execute("PRAGMA database_list").fetchone()[2],
                                    second.execute("PRAGMA database_list").fetchone()[2])
                with self.assertRaises(sqlite3.OperationalError):
                    second.execute("DELETE FROM meta")
            self.assertEqual(ol.lookup(db, meta, "1.0.0.1")["asn"], 64500)
        self.assertEqual(target.read_bytes(), b"existing file")
        self.assertEqual(set(target.parent.iterdir()), before)

    def test_policy_fixtures(self):
        fixtures = (pathlib.Path(__file__).resolve().parents[2] /
                    "conformance/exports/v1/lookup-policy-fixtures.json")
        policy = json.loads(fixtures.read_bytes())
        db, meta = self.stack.enter_context(ol.open_verified(*build(self.folder)))
        for case in policy["cases"]:
            with self.subTest(case=case["id"]):
                result = ol.lookup(db, meta, case["input"])
                if case.get("data_dependent"):
                    self.assertNotEqual(result["lookup_status"], "special")
                else:
                    for key in ("lookup_status", "verdict", "sources"):
                        self.assertEqual(result[key], case[key])
        for case in policy["invalid_inputs"]:
            with self.subTest(case=case["id"]), self.assertRaises(ValueError):
                ol.lookup(db, meta, case["input"])
        for special in policy["special_ranges"]:
            for edge in ("first", "last"):
                result = ol.lookup(db, meta, special[edge])
                self.assertEqual((result["lookup_status"], result["verdict"], result["sources"]),
                                 ("special", special["verdict"], [special["source"]]))

    def test_result_shape_and_original_mapped_literal(self):
        literal = "::FFFF:1.0.0.1"
        for result in self.answers(literal, "::1", "1.0.1.1"):
            self.assertEqual(set(result), {"ip", "lookup_status", "asn", "as_org", "network_role",
                                          "category", "signals", "verdict", "sources", "scope", "build_id"})
            self.assertEqual(set(result["signals"]), set(ol.SIGNALS))
            self.assertTrue(all(type(flag) is bool for flag in result["signals"].values()))
            self.assertEqual(result["scope"], "tier_a")
            if result["lookup_status"] == "matched":
                self.assertEqual(result["ip"], literal)
                self.assertEqual(result["asn"], 64500)

    def test_malformed_manifest_never_prints_a_result(self):
        manifest, packed = build(self.folder)
        template = pathlib.Path(manifest).read_bytes()
        for key, value in [("bytes", None), ("bytes", True), ("bytes", 1 << 60),
                           ("sha256", None), ("sha256", "z" * 64), ("export", None),
                           ("export", {"uncompressed": None}), ("export", {"records_by_family": []})]:
            with self.subTest(key=key, value=value):
                obj = json.loads(template)
                if value is None:
                    del obj["files"][0][key]
                else:
                    obj["files"][0][key] = value
                pathlib.Path(manifest).write_text(json.dumps(obj))
                code, out, err = self.run_cli(manifest, packed, "1.0.0.1")
                self.assertEqual((code, out), (2, ""))
                self.assertIn("refused", err)

    def run_cli(self, *args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        code = ol.main(list(args), stdin=io.StringIO(stdin), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_cli_arguments_stdin_and_credits(self):
        paths = build(self.folder)
        code, out, err = self.run_cli(*paths, "1.0.0.1", "2001:db8::1")
        self.assertEqual((code, [json.loads(l)["asn"] for l in out.splitlines()]),
                         (0, [64500, 64501]))
        self.assertIn("CC0-1.0", err)
        code, out, _ = self.run_cli(*paths, "-", stdin="1.0.0.1\n\nnot-an-ip\r\n2001:db8::2\n")
        self.assertEqual((code, [json.loads(l).get("lookup_status", json.loads(l).get("error")) for l in out.splitlines()]),
                         (1, ["matched", "invalid_input", "matched"]))
        code, out, _ = self.run_cli(*paths, "-", stdin=" 1.0.0.1\n1.0.0.1 \n1.0.0.1\n")
        self.assertEqual((code, [json.loads(l).get("error") for l in out.splitlines()]),
                         (1, ["invalid_input", "invalid_input", None]))
        self.assertEqual(self.run_cli(*paths, "--credits")[:2], (0, "# Attribution\nsynthetic\n"))

    def test_cli_refuses_without_answers(self):
        manifest, packed = build(self.folder, tamper=lambda m, p: p[:-1] + b"!")
        code, out, err = self.run_cli(manifest, packed, "1.0.0.1")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("refused", err)
        absent = os.path.join(self.folder, "absent.json")
        self.assertEqual(self.run_cli(absent, packed, "1.0.0.1")[0], 2)
        self.assertEqual(self.run_cli(manifest, packed)[0], 2)


@unittest.skipUnless(os.environ.get("OPENASN_DIST"), "set OPENASN_DIST for real-data checks")
class RealRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dist = os.environ["OPENASN_DIST"]
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.db, cls.meta = stack.enter_context(ol.open_verified(
            os.path.join(dist, "manifest.json"), os.path.join(dist, ol.ASSET)))

    def test_real_schema_has_every_column_the_example_reads(self):
        for table in ("v4", "v6"):
            names = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            self.assertLessEqual({"start", "end", *ol.FIELDS, *ol.SIGNALS}, names)
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_known_addresses(self):
        for text in ("8.8.8.8", "2001:4860:4860::8888", "::ffff:8.8.8.8"):
            answer = ol.lookup(self.db, self.meta, text)
            self.assertEqual((answer["lookup_status"], answer["asn"]), ("matched", 15169), text)
        self.assertEqual(ol.lookup(self.db, self.meta, "192.168.1.1")["lookup_status"], "special")

    def test_first_and_last_address_of_real_ranges(self):
        for table, text in (("v4", lambda k: str(ipaddress.ip_address(k))),
                            ("v6", lambda k: str(ipaddress.ip_address(bytes(k))))):
            sample = self.db.execute(f"SELECT start, end, asn FROM {table} WHERE rowid % 997 = 0"
                                     if table == "v4" else
                                     f"SELECT start, end, asn FROM {table} LIMIT 300").fetchall()
            self.assertTrue(sample)
            for start, end, asn in sample:
                for key in (start, end):
                    answer = ol.lookup(self.db, self.meta, text(key))
                    if answer["lookup_status"] != "special":
                        self.assertEqual((answer["lookup_status"], answer["asn"]), ("matched", asn))

    def test_credits_are_shipped_in_the_file(self):
        self.assertIn("RouteViews", self.meta["attribution"])


if __name__ == "__main__":
    unittest.main()
