#!/usr/bin/env python3
"""Build exact measured English translation narration, never Arabic recitation."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile
import zlib
from array import array

from quran_text import ROOT, REPO, COUNTS, require, sha, json_bytes, put
from quran_translation import EDITION

TAG = f"quran-{EDITION}-audio-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_english_audio.py; edition {TAG}."
SOURCE = "https://d.clearquran.com/natural-awais-zip/verses-ollie-allah-edition.zip"
SOURCE_BYTES = 318347706
INDEX_SHA = "7308f48460509cf3a58ce1c574c3b97c8c45b250d8d08ca6f3dbb7b452962334"
NOTICE_SHA = "fbc31ebe167f4fc302fc5ab7ace41abcc08ef2ebba61d8a1e626ab373851dcc0"
RATE = 22050
BITRATE = "24k"
# Each pinned source member is at most 459120 bytes. Bound decoded output to 10 minutes.
MAX_SEGMENT_PCM = RATE * 2 * 600
MAX_CHAPTER_PCM = RATE * 2 * 60 * 240
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror", "-threads", "1"]


def chapter_names(surah):
    require(1 <= surah <= len(COUNTS), "invalid surah")
    return [f"{surah:03}{i:03}.mp3" for i in
            range(1 if surah in (1, 9) else 0, COUNTS[surah - 1] + 1)]


def load_index():
    raw = (ROOT / "editions" / "clearquran-english-audio-index.json").read_bytes()
    require(sha(raw) == INDEX_SHA, "unreviewed publisher inventory")
    spec = json.loads(raw)
    require(spec["url"] == SOURCE and spec["bytes"] == SOURCE_BYTES, "invalid source pin")
    expected = {"_readme.txt"} | {n for i in range(1, 115) for n in chapter_names(i)}
    entries = spec["entries"]
    require(len(entries) == len(expected) == 6349 and {e["name"] for e in entries} == expected,
            "wrong source inventory")
    require(all(type(e["bytes"]) is int and 0 < e["bytes"] <= 459120
                and re.fullmatch(r"[a-f0-9]{8}", e["crc32"]) for e in entries),
            "invalid pinned member metadata")
    return spec


def check_zip(archive, expected):
    infos = archive.infolist()
    require(len(infos) == len(expected) and {i.filename for i in infos} == set(expected),
            "archive missing, duplicate or unreviewed members")
    for i in infos:
        e = expected[i.filename]
        require(not i.is_dir() and not i.flag_bits & 1 and i.file_size == e["bytes"]
                and f"{i.CRC:08x}" == e["crc32"], "source inventory changed: " + i.filename)


def checked_member(read, expected, name):
    require(name in expected, "unknown source member: " + name)
    e = expected[name]
    data = read(name)
    require(len(data) == e["bytes"] and f"{zlib.crc32(data):08x}" == e["crc32"],
            "source member CRC or length changed: " + name)
    return data


def decode(mp3):
    # Seekable input is essential: non-seekable MP3 pipes can retain end padding
    # because the Xing/LAME gapless metadata cannot be fully honored.
    with tempfile.NamedTemporaryFile(suffix=".mp3") as source:
        source.write(mp3)
        source.flush()
        result = subprocess.run(FFMPEG + ["-f", "mp3", "-i", source.name, "-map", "0:a:0",
                                "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(RATE),
                                "-acodec", "pcm_s16le", "-f", "s16le", "pipe:1"],
                                capture_output=True, check=True, timeout=90)
    require(not result.stderr and 0 < len(result.stdout) <= MAX_SEGMENT_PCM
            and len(result.stdout) % 2 == 0, "source PCM length/decode error")
    return result.stdout


def decode_file(mp3_path, out):
    subprocess.run(FFMPEG + ["-f", "mp3", "-i", str(mp3_path), "-map", "0:a:0",
                            "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(RATE),
                            "-acodec", "pcm_s16le", "-f", "s16le", str(out)],
                            check=True, timeout=600)


def compare_pcm(original, decoded, source_samples=None):
    """Exact sample length, and a coarse aligned-waveform integrity check (not speech recognition)."""
    require(original.stat().st_size == decoded.stat().st_size, "gapless decoded length mismatch")
    xx = yy = xy = 0
    remaining = original.stat().st_size if source_samples is None else source_samples * 2
    require(0 < remaining <= original.stat().st_size, "invalid source prefix")
    with original.open("rb") as a, decoded.open("rb") as b:
        while remaining:
            x = a.read(min(131072, remaining))
            require(len(x) > 0, "source PCM truncated")
            remaining -= len(x)
            y = b.read(len(x))
            require(len(y) == len(x), "decoded PCM truncated")
            ax, ay = array("h", x), array("h", y)
            # Sample every 16th PCM position; aligned lengths are separately exact.
            for u, v in zip(ax[::16], ay[::16]):
                xx += u * u
                yy += v * v
                xy += u * v
    require(xx > 0 and yy > 0, "silent narration")
    corr = xy / math.sqrt(xx * yy)
    require(corr >= 0.80, f"encoded waveform shifted or degraded ({corr:.3f})")
    return round(corr, 6)


def ms(samples):
    return round(samples * 1000 / RATE)


def ref(record):
    return {"url": URL + record["name"], "sha256": record["sha256"], "bytes": record["bytes"]}


def encoder_transport_padding(samples):
    """Make MPEG-2 final frame gapless representable without moving any source boundary.

    With the 576-sample frame and libmp3lame/decoder combined initial skip
    of 1105, the final packet cannot discard more than 576 samples. For
    positive remaining lengths 1..46 the shortest exactly decoded
    transport remainder is 2*576-1105 = 47. Explicitly append only that
    missing zero tail. All other lengths need no transport padding.
    """
    require(type(samples) is int and samples > 0, "invalid source PCM sample count")
    remainder = samples % 576
    return 47 - remainder if 0 < remainder < 47 else 0


def encode_verified_pcm(pcm, encoded, decoded, samples):
    require(pcm.stat().st_size == samples * 2, "source PCM size mismatch")
    padding = encoder_transport_padding(samples)
    if padding:
        with pcm.open("ab") as f:
            f.write(b"\0" * (padding * 2))
    subprocess.run(FFMPEG + ["-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", str(pcm),
                            "-map_metadata", "-1", "-codec:a", "libmp3lame", "-b:a", BITRATE,
                            "-write_xing", "1", "-id3v2_version", "0",
                            "-write_id3v1", "0", str(encoded)],
                   check=True, timeout=600)
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_name,codec_type,sample_rate,channels,bit_rate", "-of", "json", str(encoded)],
        capture_output=True, check=True, timeout=60).stdout)
    streams = probe.get("streams", [])
    require(len(streams) == 1 and streams[0] == {
        "codec_name": "mp3", "codec_type": "audio", "sample_rate": str(RATE),
        "channels": 1, "bit_rate": "24000"}, "unexpected encoded audio profile")
    decode_file(encoded, decoded)
    require(decoded.stat().st_size == (samples + padding) * 2,
            f"gapless decoded length mismatch: source={samples}, transportPadding={padding}, "
            f"expected={samples + padding}, decoded={decoded.stat().st_size // 2}")
    return padding


def build_chapter(surah, names, read, expected, output):
    lead_in = surah not in (1, 9)
    first = 0 if lead_in else 1
    require(names and names == [f"{surah:03}{i:03}.mp3" for i in range(first, first + len(names))],
            "non-contiguous chapter source members")
    require(all(n in expected for n in names), "missing chapter source members")
    count = 0
    segments = []
    stem = f"{EDITION}_{surah:03}"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pcm-", dir=output) as temp:
        t = Path(temp)
        pcm, decoded, encoded = t / "source.pcm", t / "decoded.pcm", t / "encoded.mp3"
        with pcm.open("wb") as file:
            for n in names:
                data = checked_member(read, expected, n)
                samples = decode(data)
                size = len(samples) // 2
                require(count * 2 + len(samples) <= MAX_CHAPTER_PCM, "chapter PCM exceeds bound")
                file.write(samples)
                ayah = int(n[3:6])
                segments.append({"ayah": ayah if ayah else None,
                                 "startSample": count, "endSample": count + size,
                                 "startMs": ms(count), "endMs": ms(count + size),
                                 "sourceName": n, "sourceSha256": sha(data),
                                 "sourceBytes": len(data), "sourceCrc32": expected[n]["crc32"]})
                count += size
        padding = encode_verified_pcm(pcm, encoded, decoded, count)
        corr = compare_pcm(pcm, decoded, count)
        record = put(output, stem + ".mp3", encoded.read_bytes())
    timing = {"schemaVersion": 1, "edition": EDITION, "language": "en", "surah": surah,
              "kind": "measured-source-segments", "sampleRate": RATE,
              "sourceSamples": count, "terminalEncoderPaddingSamples": padding,
              "decodedSamples": count + padding, "durationMs": ms(count + padding),
              "audioSha256": record["sha256"], "audioBytes": record["bytes"],
              "qualityCheck": {"alignedPcmCorrelation": corr},
              "leadIn": segments[0] if lead_in else None,
              "ayahs": segments[1:] if lead_in else segments}
    timing_rec = put(output, stem + "_segments.json", json_bytes(timing))
    return {"surah": surah, "ayahCount": len(timing["ayahs"]),
            "audio": {**ref(record), "durationMs": ms(count + padding)}, "timing": ref(timing_rec)}


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build(path, output):
    spec = load_index()
    require(path.stat().st_size == SOURCE_BYTES, "archive length differs from reviewed source")
    expected = {e["name"]: e for e in spec["entries"]}
    output.mkdir(parents=True, exist_ok=True)
    surahs = []
    with zipfile.ZipFile(path) as a:
        check_zip(a, expected)
        notice = checked_member(a.read, expected, "_readme.txt")
        require(sha(notice) == NOTICE_SHA, "publisher narration notice changed")
        for surah in range(1, 115):
            try:
                entry = build_chapter(surah, chapter_names(surah), a.read, expected, output)
            except Exception as error:
                raise RuntimeError(f"surah {surah:03} failed validation: {error}") from error
            require(entry["ayahCount"] == COUNTS[surah - 1], "incomplete chapter")
            surahs.append(entry)
            print("Verified", surah, entry["audio"]["durationMs"], flush=True)
    narration = {"kind": "translation-narration", "language": "en",
                 "edition": "Clear Quran — Allah Edition, Ollie English narration",
                 "sourceUrl": SOURCE, "sourceLink": "https://clearquran.com/",
                 "sourceBytes": SOURCE_BYTES, "sourceSha256": file_sha(path),
                 "sourceIndexSha256": INDEX_SHA, "license": "CC-BY-ND-4.0",
                 "licenseUrl": "https://clearquran.com/download/",
                 "attribution": "Translation by Talal Itani, ClearQuran.com",
                 "voice": "Ollie", "audioProduction": "Awais Mahmood",
                 "sourceNotice": notice.decode("utf-8"),
                 "encoding": {"codec": "MP3", "sampleRate": RATE, "channels": 1, "bitrateKbps": 24},
                 "timingKind": "measured-source-segments",
                 "timingExplanation": "Measured decoded source segment boundaries; explicitly measured terminal encoder transport zero padding outside verses if needed; not word alignment or independent spoken-text transcription."}
    manifest = {"schemaVersion": 1, "edition": EDITION, "language": "en",
                "kind": "translation-narration", "narration": narration, "surahs": surahs}
    records = []
    for s in surahs:
        for kind in ("audio", "timing"):
            r = s[kind]
            records.append({"name": r["url"].split("/")[-1], "bytes": r["bytes"], "sha256": r["sha256"]})
    records.append(put(output, "chapters.json", json_bytes(manifest)))
    require(len(records) == 229 and {p.name for p in output.iterdir()} == {r["name"] for r in records},
            "unexpected narration asset inventory")
    return records


def publish(output, records):
    from quran_release import api, pages, upload_all, BASE
    require(os.environ.get("GITHUB_REPOSITORY") == REPO and os.environ.get("GITHUB_REF") == "refs/heads/main",
            "publication only from intended main")
    require(len(records) == 229, "wrong audio release asset count")
    found = [r for r in pages(BASE + "/releases") if r.get("tag_name") == TAG]
    require(len(found) <= 1, "duplicate audio release tag")
    if found:
        release = found[0]
        require(MARKER in (release.get("body") or ""), "unrelated audio release")
    else:
        release = api("POST", BASE + "/releases", {
            "tag_name": TAG, "target_commitish": os.environ["GITHUB_SHA"],
            "name": "Clear Quran — Allah Edition English narration (measured segments v1)",
            "body": ("English translation narration, not Arabic recitation. Translation by Talal Itani, ClearQuran.com. "
                     "Ollie narration, audio production by Awais Mahmood; publisher's CC BY-ND 4.0 plus explicit format/conversion permissions. "
                     "114 MP3 surahs, measured PCM-based verse segments and distinct unnumbered prefaces. "
                     "No word alignment or independent spoken-text verification. Source: https://clearquran.com/download/\n\n" + MARKER),
            "draft": True, "prerelease": False})
    upload_all(release, output, records)
    if release["draft"]:
        result = api("PATCH", BASE + f"/releases/{release['id']}", {"draft": False, "make_latest": "false"})
        require(result.get("draft") is False and result.get("tag_name") == TAG, "publication not confirmed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    source = args.source or args.work / "publisher.zip"
    if args.source is None and not source.exists():
        part = source.with_suffix(".part")
        subprocess.run(["curl", "--fail", "--location", "--proto", "=https",
                        "--retry", "4", "--connect-timeout", "20", "--max-time", "1800",
                        "--max-filesize", str(SOURCE_BYTES), "--output", str(part), SOURCE], check=True)
        require(part.stat().st_size == SOURCE_BYTES, "download length changed")
        part.replace(source)
    output = args.work / "assets"
    records = build(source, output)
    if args.publish:
        publish(output, records)


if __name__ == "__main__":
    main()
