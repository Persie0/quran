#!/usr/bin/env python3
"""Package the exact licensed Tanzil text without changing its ayah strings."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
REPO = "Persie0/quran"
EDITION = "ara-tanzil-uthmani-v1"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
COUNTS = (7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,
          135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,
          54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,
          11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,
          22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,
          5,4,5,6)
NOTICE_START = b"# PLEASE DO NOT REMOVE OR CHANGE THIS COPYRIGHT BLOCK"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def load_spec():
    spec = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(spec["id"] == EDITION and spec["language"] == "ar" and spec["license"] == "CC-BY-3.0",
            "source edition identity changed")
    require(spec["sourceUrl"] ==
            "https://tanzil.net/pub/download/index.php?quranType=uthmani&outType=txt-2&marks=true&sajdah=true&tatweel=true&agree=true",
            "unreviewed Quran download source")
    require(spec["licenseUrl"] == "https://tanzil.net/docs/Text_License"
            and spec["sourceLink"] == "https://tanzil.net/", "source attribution changed")
    require(spec["metadata"]["sourceUrl"] == "https://tanzil.net/res/text/metadata/quran-data.xml"
            and spec["metadata"]["license"] == "cc-by"
            and spec["metadata"]["licenseVersion"] is None, "metadata source/license changed")
    for record in (spec, spec["metadata"]):
        require(re.fullmatch(r"[a-f0-9]{64}", record["sourceSha256"])
                and 0 < record["sourceBytes"] <= 10_000_000, "invalid source pin")
    return spec


def read_pinned(path, spec):
    require(path.stat().st_size == spec["sourceBytes"], f"pinned file length mismatch: {path.name}")
    data = path.read_bytes()
    require(sha(data) == spec["sourceSha256"], f"pinned source hash mismatch: {path.name}")
    return data


def metadata_records(data, counts=COUNTS):
    require(b"<!DOCTYPE" not in data.upper() and b"<!ENTITY" not in data.upper(),
            "unsafe XML declaration")
    root = ET.fromstring(data)
    require(root.tag == "quran" and root.get("type") == "metadata"
            and root.get("version") == "1.0"
            and root.get("copyright") == "(C) 2008-2009 Tanzil.info"
            and root.get("license") == "cc-by", "metadata identity/license mismatch")
    rows = root.findall("./suras/sura")
    require(len(rows) == len(counts), "surah metadata count mismatch")
    out = []
    offset = 0
    for number, (row, count) in enumerate(zip(rows, counts), 1):
        require(row.get("index") == str(number) and row.get("ayas") == str(count)
                and row.get("start") == str(offset), f"surah metadata mismatch: {number}")
        names = {field: row.get(attr) for field, attr in
                 (("nameArabic", "name"), ("nameLatin", "tname"), ("nameEnglish", "ename"))}
        require(all(names.values()), "surah metadata title missing")
        out.append({"surah": number, "ayahCount": count, **names})
        offset += count
    return out


def parse_text(data, counts=COUNTS):
    """Split only the source line and identity delimiters, never alter Unicode text."""
    before, delimiter, after = data.partition(b"\n\n\n" + NOTICE_START)
    require(bool(delimiter), "exact source notice separator missing")
    notice = NOTICE_START + after
    require(notice.startswith(NOTICE_START + b"\n")
            and b"Tanzil Quran Text (Uthmani, Version 1.1)" in notice
            and b"Copyright (C) 2007-2026 Tanzil Project" in notice
            and b"Creative Commons Attribution 3.0" in notice
            and notice.endswith(b"#====================================================================\n")
            and all(line.startswith(b"#") for line in notice.split(b"\n")[:-1]),
            "source notice incomplete or changed")
    lines = before.split(b"\n")
    expected = [(s, a) for s, count in enumerate(counts, 1) for a in range(1, count + 1)]
    require(len(lines) == len(expected), "numbered ayah count mismatch")
    surahs = [[] for _ in counts]
    for line, (surah, ayah) in zip(lines, expected):
        pieces = line.split(b"|")
        require(len(pieces) == 3 and pieces[0] == str(surah).encode("ascii")
                and pieces[1] == str(ayah).encode("ascii"), f"ayah identity mismatch: {surah}:{ayah}")
        text = pieces[2].decode("utf-8", errors="strict")
        require(bool(text) and "\r" not in text, f"empty or invalid ayah: {surah}:{ayah}")
        surahs[surah - 1].append({"ayah": ayah, "text": text})
    # Explicit round-trip proof: every Quran source byte, delimiter and notice is reproduced.
    rebuilt = b"\n".join(f"{surah}|{row['ayah']}|".encode("ascii") + row["text"].encode("utf-8")
                         for surah, ayahs in enumerate(surahs, 1) for row in ayahs)
    require(rebuilt + b"\n\n\n" + notice == data, "source byte round-trip mismatch")
    return surahs, notice.decode("utf-8", errors="strict")


def put(directory, name, data):
    path = directory / name
    path.write_bytes(data)
    return {"name": name, "bytes": len(data), "sha256": sha(data)}


def build(spec, text_path, metadata_path, work):
    data = read_pinned(text_path, spec)
    md = metadata_records(read_pinned(metadata_path, spec["metadata"]))
    surahs, notice = parse_text(data)
    require(len(surahs) == 114 and sum(map(len, surahs)) == 6236, "incorrect Quran coverage")
    work.mkdir(parents=True, exist_ok=True)
    records, entries = [], []
    for identity, ayahs in zip(md, surahs):
        number = identity["surah"]
        payload = {"schemaVersion": 1, "edition": EDITION, "language": "ar", "surah": number,
                   "sourceLink": spec["sourceLink"], "sourceNotice": notice, "ayahs": ayahs}
        name = f"{EDITION}_{number:03}.json"
        record = put(work, name, json_bytes(payload))
        records.append(record)
        entries.append({**identity, "text": {"url": URL + name,
                                           "sha256": record["sha256"], "bytes": record["bytes"]},
                        "audio": None, "timing": None})
    edition = {k: spec[k] for k in ("id", "language", "name", "license", "sourceUrl", "licenseUrl",
                                     "sourceLink", "sourceSha256", "script", "reading", "attribution")}
    edition["sourceNotice"] = notice
    manifest = {"schemaVersion": 1, "edition": edition, "metadata": spec["metadata"],
                "narration": {"mode": "unavailable", "language": "ar"}, "surahs": entries}
    records.append(put(work, "chapters.json", json_bytes(manifest)))
    require(set(p.name for p in work.iterdir()) == {r["name"] for r in records}
            and len(records) == 115, "unexpected output inventory")
    print("Verified 114 surahs and 6236 ayahs; manifest", records[-1], flush=True)
    return records


def bundle(spec, assets, records, output):
    dictionary = {r["name"]: (assets / r["name"]).read_text(encoding="utf-8")
                  for r in sorted(records, key=lambda x: x["name"])}
    for record in records:
        raw = dictionary[record["name"]].encode("utf-8")
        require(len(raw) == record["bytes"] and sha(raw) == record["sha256"], "asset changed")
    raw = json.dumps(dictionary, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = gzip.compress(raw, mtime=0)
    require(gzip.decompress(compressed) == raw, "bundle integrity mismatch")
    output.mkdir(parents=True, exist_ok=True)
    name = f"{EDITION}.json.gz"
    record = put(output, name, compressed)
    manifest = records[-1]
    registry = {k: spec[k] for k in ("id", "language", "name", "license")}
    registry["manifest"] = {"url": URL + "chapters.json", "sha256": manifest["sha256"],
                            "bytes": manifest["bytes"], "bundle": {
                                "path": f"scripture/{name}", "sha256": record["sha256"],
                                "bytes": record["bytes"]}}
    put(output, f"{EDITION}-registry.json", json_bytes(registry))
    print("Verified offline bundle", record, flush=True)


def fetch(path, spec):
    if not path.exists():
        part = path.with_suffix(path.suffix + ".part")
        subprocess.run(["curl", "--fail", "--location", "--proto", "=https",
                        "--retry", "4", "--connect-timeout", "20", "--max-time", "180",
                        "--max-filesize", str(spec["sourceBytes"]), "--output", str(part),
                        spec["sourceUrl"]], check=True)
        read_pinned(part, spec)
        part.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    spec = load_spec()
    args.work.mkdir(parents=True, exist_ok=True)
    source = args.source or args.work / "quran-uthmani.txt"
    md = args.metadata or args.work / "quran-data.xml"
    if args.source is None:
        fetch(source, spec)
    if args.metadata is None:
        fetch(md, spec["metadata"])
    destination = args.work / "assets"
    records = build(spec, source, md, destination)
    if args.bundle:
        bundle(spec, destination, records, args.bundle)
    if args.publish:
        from quran_release import publish
        publish(spec, destination, records)


if __name__ == "__main__":
    main()
