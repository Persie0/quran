import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import zipfile
import zlib

import quran_english_audio as audio


class EnglishAudioTests(unittest.TestCase):
    def test_pinned_inventory_complete(self):
        spec = audio.load_index()
        self.assertEqual(len(spec["entries"]), 6349)
        self.assertEqual(len(audio.chapter_names(1)), 7)
        self.assertEqual(audio.chapter_names(2)[0], "002000.mp3")
        self.assertEqual(audio.chapter_names(9)[0], "009001.mp3")

    def test_zip_inventory_and_crc_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.zip"
            with zipfile.ZipFile(p, "w") as a:
                a.writestr("001001.mp3", b"sample")
            expected = {"001001.mp3": {"bytes": 6, "crc32": f"{zlib.crc32(b'sample'):08x}"}}
            with zipfile.ZipFile(p) as a:
                audio.check_zip(a, expected)
                self.assertEqual(audio.checked_member(a.read, expected, "001001.mp3"), b"sample")
                with self.assertRaises(ValueError):
                    audio.checked_member(lambda n: b"damagd", expected, "001001.mp3")
                with self.assertRaises(ValueError):
                    audio.check_zip(a, {**expected, "missing.mp3": {"bytes": 1, "crc32": "00000000"}})

    def test_samples_and_leadin_gapless(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            source = p / "tone.mp3"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=24000",
                            "-t", "0.37", "-ac", "1", "-b:a", "48k", str(source)], check=True)
            data = source.read_bytes()
            expected = {"bytes": len(data), "crc32": f"{zlib.crc32(data):08x}"}
            entries = {"002000.mp3": expected, "002001.mp3": expected, "002002.mp3": expected}
            result = audio.build_chapter(2, ["002000.mp3", "002001.mp3", "002002.mp3"],
                                         lambda n: data, entries, p)
            timing = json.loads((p / result["timing"]["url"].split("/")[-1]).read_text())
            self.assertIsNone(timing["leadIn"]["ayah"])
            self.assertEqual([x["ayah"] for x in timing["ayahs"]], [1, 2])
            self.assertEqual(timing["leadIn"]["startSample"], 0)
            self.assertEqual(timing["leadIn"]["endSample"], timing["ayahs"][0]["startSample"])
            self.assertEqual(timing["ayahs"][0]["endSample"], timing["ayahs"][1]["startSample"])
            self.assertEqual(timing["ayahs"][-1]["endSample"], timing["decodedSamples"])
            mp3 = p / result["audio"]["url"].split("/")[-1]
            self.assertEqual(len(audio.decode(mp3.read_bytes())) // 2, timing["decodedSamples"])
            with self.assertRaises(ValueError):
                audio.build_chapter(2, ["002000.mp3", "002001.mp3", "002003.mp3"],
                                    lambda n: data, entries, p)
