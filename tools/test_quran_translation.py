import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

import quran_text as arabic
import quran_translation as t


class TranslationTests(unittest.TestCase):
    # Synthetic test-only word fields, not either Quran edition.
    BORDER = b"#===================================================================\n"
    NOTICE = (BORDER + b"# Name: Clear Quran (Allah Edition)\n# Translator: Talal Itani\n"
              b"# Last Update: October 9, 2026\n# License: CC BY-ND 4.0\n"
              b"# trailing spaces preserved  \n" + BORDER)
    SOURCE = b"1|1|Fixture text A.\n1|2|Fixture text B.  \n2|1|Fixture text C.\n\n" + NOTICE

    def test_exact_text_roundtrip_including_notice_and_spaces(self):
        surahs, notice = t.parse_translation(self.SOURCE, self.NOTICE, counts=(2, 1))
        self.assertEqual(surahs, [[{"ayah": 1, "text": "Fixture text A."},
                                  {"ayah": 2, "text": "Fixture text B.  "}],
                                 [{"ayah": 1, "text": "Fixture text C."}]])
        self.assertEqual(notice.encode(), self.NOTICE)

    def test_invalid_identity_and_changed_notice_rejected(self):
        for bad in (self.SOURCE.replace(b"1|2|", b"1|1|"),
                    self.SOURCE.replace(b"2|1|", b"2|0|"),
                    self.SOURCE.replace(b"Fixture text C.", b""),
                    self.SOURCE.replace(b"Fixture text A.", b"Fixture|extra"),
                    self.SOURCE.replace(b"October 9", b"October 8"),
                    self.SOURCE.replace(b"Fixture text A.", b"\xff")):
            with self.subTest(bad=bad), self.assertRaises((ValueError, UnicodeDecodeError)):
                t.parse_translation(bad, self.NOTICE, counts=(2, 1))

    def test_zip_source_and_member_hashes_verified(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "fixture.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("source.txt", self.SOURCE)
                archive.writestr("_readme.txt", self.NOTICE)
            spec = {"sourceBytes": path.stat().st_size, "sourceSha256": t.sha(path.read_bytes()),
                    "sourceMember": "source.txt", "sourceMemberBytes": len(self.SOURCE),
                    "sourceMemberSha256": t.sha(self.SOURCE), "noticeMember": "_readme.txt",
                    "noticeBytes": len(self.NOTICE), "noticeSha256": t.sha(self.NOTICE)}
            self.assertEqual(t.read_translation_zip(path, spec), (self.SOURCE, self.NOTICE))
            with self.assertRaisesRegex(ValueError, "member hash mismatch"):
                t.read_translation_zip(path, {**spec, "sourceMemberSha256": "0" * 64})
            with self.assertRaisesRegex(ValueError, "pinned source hash mismatch"):
                t.read_translation_zip(path, {**spec, "sourceSha256": "0" * 64})
            with zipfile.ZipFile(path, "a") as archive:
                archive.writestr("unexpected.txt", b"unexpected")
            with self.assertRaisesRegex(ValueError, "unexpected translation archive members"):
                t.read_translation_zip(path, {**spec, "sourceBytes": path.stat().st_size,
                                              "sourceSha256": t.sha(path.read_bytes())})

    def test_distinct_edition_and_exact_attribution(self):
        spec = t.load_spec()
        self.assertEqual(spec["attribution"], "Translation by Talal Itani, ClearQuran.com")
        self.assertEqual(spec["kind"], "translation-of-meanings")
        self.assertEqual(spec["metadata"], arabic.load_spec()["metadata"])
        self.assertNotEqual(t.TAG, arabic.TAG)
        self.assertEqual(len(t.COUNTS), 114)
        self.assertEqual(sum(t.COUNTS), 6236)

    def test_release_guard_does_not_accept_an_arabic_marker(self):
        spec = t.load_spec()
        old = {"tag_name": t.TAG, "body": "Managed by tools/quran_release.py; edition " + arabic.TAG}
        with self.assertRaisesRegex(ValueError, "unrelated translation release"):
            t.draft(spec, None, lambda _: [old], "https://api.github.com")
        match = {"tag_name": t.TAG, "body": t.MARKER, "draft": False}
        self.assertEqual(t.draft(spec, None, lambda _: [match], "https://api.github.com"), match)


if __name__ == "__main__":
    unittest.main()
