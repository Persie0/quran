import json
from pathlib import Path
import tempfile
import unittest
import sqlite3

import quran_indonesian as q


class IndonesianTests(unittest.TestCase):
    def test_strict_ordered_exact_rows_and_footnotes(self):
        rows = [(1, 1, 1, "  asli (1).", "Catatan\n asli  "), (2, 1, 2, 'ujung"', "")]
        actual = q.validate_rows(rows, counts=(2,))
        self.assertEqual(actual, [[{"ayah": 1, "sourceId": 1, "text": rows[0][3], "footnotes": rows[0][4]},
                                   {"ayah": 2, "sourceId": 2, "text": rows[1][3], "footnotes": ""}]])
        for bad in ([rows[1],rows[0]], [(1,1,1,"", "") , rows[1]],
                    [rows[0],(3,1,2,"asli","")], [rows[0],(2,1,2,"asli",None)]):
            with self.assertRaises(ValueError):
                q.validate_rows(bad, counts=(2,))

    def test_sqlite_read_only_schema_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.sqlite"
            conn = sqlite3.connect(p)
            conn.execute('CREATE TABLE translations (id INTEGER NOT NULL PRIMARY KEY, sura INTEGER, aya INTEGER, translation TEXT, footnotes TEXT)')
            rows=[(1,1,1,"  asli (1).","Catatan\n asli  "),(2,1,2,'ujung"',"")]
            conn.executemany("INSERT INTO translations VALUES (?,?,?,?,?)",rows)
            conn.commit(); conn.close()
            before = p.read_bytes()
            self.assertEqual(q.read_rows(p), rows)
            self.assertEqual(p.read_bytes(), before)
            conn = sqlite3.connect(p);conn.execute("CREATE TABLE unrelated (x TEXT)");conn.close()
            with self.assertRaises(ValueError):
                q.read_rows(p)

    def test_edition_terms_pinned(self):
        s=q.load_spec()
        self.assertEqual(s["id"], "ind-quranenc-affairs-1-0-1")
        self.assertEqual(s["sourceVersion"], "1.0.1")
        self.assertIn("QuranEnc.com", s["attribution"])
        self.assertEqual(s["language"], "id")
