import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import quran_text as q
import quran_release as release


class QuranTests(unittest.TestCase):
    # Synthetic parser-only fixture fields, not Quran content and never distributed.
    NOTICE = (q.NOTICE_START + b"\n# Tanzil Quran Text (Uthmani, Version 1.1)\n"
              b"# Copyright (C) 2007-2026 Tanzil Project\n"
              b"# Creative Commons Attribution 3.0\n"
              b"# preserve trailing spaces  \n#====================================================================\n")
    DATA = b"1|1|fixture-A\n1|2|fixture-B  \n2|1|fixture-C\n\n\n" + NOTICE
    METADATA = (
        '<quran type="metadata" version="1.0" copyright="(C) 2008-2009 Tanzil.info" license="cc-by">'
        '<suras><sura index="1" ayas="2" start="0" name="fixture" tname="fixture" ename="fixture"/>'
        '<sura index="2" ayas="1" start="2" name="fixture" tname="fixture" ename="fixture"/></suras></quran>'
    ).encode()

    def test_exact_identity_text_and_notice_roundtrip(self):
        surahs, notice = q.parse_text(self.DATA, counts=(2, 1))
        self.assertEqual(surahs, [[{"ayah": 1, "text": "fixture-A"},
                                  {"ayah": 2, "text": "fixture-B  "}],
                                 [{"ayah": 1, "text": "fixture-C"}]])
        self.assertEqual(notice.encode(), self.NOTICE)

    def test_reject_duplicate_missing_changed_number_and_notice(self):
        for bad in (self.DATA.replace(b"1|2|", b"1|1|"),
                    self.DATA.replace(b"2|1|", b"2|0|"),
                    self.DATA.replace(b"1|2|fixture-B  \n", b""),
                    self.DATA.replace(b"fixture-C", b""),
                    self.DATA.replace(q.NOTICE_START, b"# changed"),
                    self.DATA.replace(b"2026 Tanzil", b"2025 Tanzil"),
                    self.DATA.replace(b"fixture-A", b"fixture|extra"),
                    self.DATA.replace(b"fixture-A", b"\xff")):
            with self.subTest(bad=bad), self.assertRaises((ValueError, UnicodeDecodeError)):
                q.parse_text(bad, counts=(2, 1))

    def test_metadata_independent_identity_counts_and_offsets(self):
        rows = q.metadata_records(self.METADATA, counts=(2, 1))
        self.assertEqual(rows[1]["surah"], 2)
        self.assertEqual(rows[1]["ayahCount"], 1)
        for bad in (self.METADATA.replace(b'ayas="2"', b'ayas="3"'),
                    self.METADATA.replace(b'start="2"', b'start="1"'),
                    self.METADATA.replace(b'index="2"', b'index="1"'),
                    self.METADATA.replace(b'license="cc-by"', b'license="unknown"'),
                    b"<!DOCTYPE quran [<!ENTITY x SYSTEM 'file:///etc/passwd'>]>" + self.METADATA):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                q.metadata_records(bad, counts=(2, 1))

    def test_source_pins_and_counts(self):
        self.assertEqual(len(q.COUNTS), 114)
        self.assertEqual(sum(q.COUNTS), 6236)
        self.assertEqual(q.COUNTS[0], 7)
        self.assertEqual(q.COUNTS[-1], 6)
        spec = q.load_spec()
        self.assertEqual(spec["license"], "CC-BY-3.0")
        self.assertIsNone(spec["metadata"]["licenseVersion"])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "fixture"
            source = b"exact test source"
            path.write_bytes(source)
            pin = {"sourceBytes": len(source), "sourceSha256": hashlib.sha256(source).hexdigest()}
            self.assertEqual(q.read_pinned(path, pin), source)
            path.write_bytes(b"X" + source[1:])
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                q.read_pinned(path, pin)

    def test_remote_inventory_must_match_size_digest_and_names(self):
        record = {"name": "fixture.json", "bytes": 42, "sha256": "a" * 64}
        asset = {"name": "fixture.json", "size": 42, "digest": "sha256:" + "a" * 64,
                 "state": "uploaded"}
        release.check_inventory({"fixture.json": asset}, [record], complete=True)
        for bad in ({}, {"fixture.json": {**asset, "size": 43}},
                    {"fixture.json": {**asset, "digest": None}},
                    {"fixture.json": {**asset, "state": "starter"}},
                    {"fixture.json": asset, "unrelated.json": asset}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                release.check_inventory(bad, [record], complete=True)

    def test_refuse_unrelated_release(self):
        with patch.object(release, "pages", return_value=[{"tag_name": q.TAG, "body": "unrelated"}]):
            with self.assertRaisesRegex(ValueError, "unrelated release"):
                release.draft(q.load_spec())
        original = {"tag_name": q.TAG, "body": release.MARKER, "draft": False}
        with patch.object(release, "pages", return_value=[original]):
            self.assertEqual(release.draft(q.load_spec()), original)


if __name__ == "__main__":
    unittest.main()
