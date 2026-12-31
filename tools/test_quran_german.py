import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import quran_enc_packaging as shared
import quran_german as q


class GermanTests(unittest.TestCase):
    def test_pinned_edition_identity_and_left_to_right(self):
        spec = q.load_spec()
        self.assertEqual(spec["language"], "de-DE")
        self.assertEqual(spec["textDirection"], "ltr")
        self.assertEqual(spec["sourceVersion"], "1.0.16")
        self.assertEqual(spec["sourceFootnoteCount"], 28)
        self.assertIn("Rowwad Translation Center", spec["attribution"])

    def test_shared_parser_retains_german_whitespace_and_marks(self):
        rows = [(1, 1, 1, " Über  Größe [1].", " Anmerkung\n  "), (2, 1, 2, "Zweite", "")]
        actual = shared.validate_rows(rows, counts=(2,))
        self.assertEqual(actual[0][0]["text"], rows[0][3])
        self.assertEqual(actual[0][0]["footnotes"], rows[0][4])
        self.assertEqual(actual[0][1]["sourceId"], 2)
        with self.assertRaises(ValueError):
            shared.validate_rows([rows[1], rows[0]], counts=(2,))

    def test_packaging_uses_edition_identity_not_indonesian_defaults(self):
        spec = q.load_spec()
        rows = [(n,n,1, " Über  Größe [1].", " Anmerkung\n  ") for n in range(1,115)]
        fake_metadata = [{"surah": n, "ayahCount": 1} for n in range(1,115)]
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)/"assets"
            with patch.object(shared, "read_source", return_value=rows), \
                 patch.object(shared, "validate_rows", side_effect=lambda r: [[{"sourceId": x[0], "ayah": x[2], "text": x[3], "footnotes": x[4]}] for x in r]), \
                 patch.object(shared, "read_pinned", return_value=b""), \
                 patch.object(shared, "metadata_records", return_value=fake_metadata):
                records = shared.build(spec, None, None, output)
            self.assertEqual(len(records), 115)
            manifest = json.loads((output/"chapters.json").read_bytes())
            self.assertEqual(manifest["edition"]["textDirection"], "ltr")
            self.assertEqual(manifest["narration"]["language"], "de-DE")
            self.assertIsNone(manifest["surahs"][0]["audio"])
            self.assertIsNone(manifest["surahs"][0]["timing"])
            self.assertIn(q.EDITION, manifest["surahs"][0]["text"]["url"])
            chapter = json.loads((output/f"{q.EDITION}_001.json").read_bytes())
            self.assertEqual(chapter["language"], "de-DE")
            self.assertEqual(chapter["ayahs"][0]["text"], rows[0][3])
            self.assertEqual(chapter["ayahs"][0]["footnotes"], rows[0][4])
