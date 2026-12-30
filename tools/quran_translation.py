#!/usr/bin/env python3
"""Package the publisher's exact English translation, never altered Quran Arabic."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import zipfile

from quran_text import ROOT, REPO, COUNTS, require, sha, json_bytes, read_pinned
from quran_text import metadata_records, put, fetch, load_spec as arabic_spec

EDITION = "eng-clearquran-allah-20261009"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_translation.py; edition {TAG}."


def load_spec():
    spec = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(spec["id"] == EDITION and spec["language"] == "en"
            and spec["kind"] == "translation-of-meanings" and spec["license"] == "CC-BY-ND-4.0",
            "unreviewed translation identity")
    require(spec["sourceUrl"] == "https://d.clearquran.com/text/clearquran-txt-allah-edition.zip"
            and spec["licenseUrl"] == "https://clearquran.com/download/"
            and spec["sourceLink"] == "https://clearquran.com/"
            and spec["attribution"] == "Translation by Talal Itani, ClearQuran.com",
            "translation source or attribution changed")
    require(spec["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    for hash_key, size_key in (("sourceSha256", "sourceBytes"),
                               ("sourceMemberSha256", "sourceMemberBytes"),
                               ("noticeSha256", "noticeBytes")):
        require(re.fullmatch(r"[a-f0-9]{64}", spec[hash_key])
                and 0 < spec[size_key] <= 10_000_000, "invalid translation source pin")
    return spec


def read_translation_zip(path, spec):
    read_pinned(path, spec)  # Pin the complete exact publisher archive, not just member names.
    expected = {spec["sourceMember"]: (spec["sourceMemberBytes"], spec["sourceMemberSha256"]),
                spec["noticeMember"]: (spec["noticeBytes"], spec["noticeSha256"])}
    with zipfile.ZipFile(path) as source:
        entries = source.infolist()
        require(len(entries) == len(expected) and set(e.filename for e in entries) == set(expected),
                "unexpected translation archive members")
        result = {}
        for member in entries:
            count, digest = expected[member.filename]
            require(member.file_size == count, "translation member length mismatch")
            data = source.read(member)
            require(len(data) == count and sha(data) == digest, "translation member hash mismatch")
            result[member.filename] = data
    return result[spec["sourceMember"]], result[spec["noticeMember"]]


def parse_translation(data, notice, counts=COUNTS):
    require(notice.startswith(b"#===================================================================\n")
            and notice.endswith(b"#===================================================================\n")
            and b"Name: Clear Quran (Allah Edition)" in notice
            and b"Translator: Talal Itani" in notice
            and b"Last Update: October 9, 2026" in notice
            and b"License: CC BY-ND 4.0" in notice
            and all(line.startswith(b"#") for line in notice.split(b"\n")[:-1]),
            "publisher notice missing or changed")
    require(data.endswith(b"\n\n" + notice), "appended translation notice differs from README")
    text = data[:-len(notice) - 2]
    expected = [(s, a) for s, count in enumerate(counts, 1) for a in range(1, count + 1)]
    lines = text.split(b"\n")
    require(len(lines) == len(expected), "translation ayah count mismatch")
    surahs = [[] for _ in counts]
    for line, (surah, ayah) in zip(lines, expected):
        pieces = line.split(b"|")
        require(len(pieces) == 3 and pieces[0] == str(surah).encode("ascii")
                and pieces[1] == str(ayah).encode("ascii"), f"translation ayah identity mismatch: {surah}:{ayah}")
        wording = pieces[2].decode("utf-8", errors="strict")
        require(bool(wording) and "\r" not in wording, f"invalid translation text: {surah}:{ayah}")
        surahs[surah - 1].append({"ayah": ayah, "text": wording})
    reconstructed = b"\n".join(f"{surah}|{row['ayah']}|".encode("ascii") + row["text"].encode("utf-8")
                                for surah, ayahs in enumerate(surahs, 1) for row in ayahs)
    require(reconstructed + b"\n\n" + notice == data, "translation source byte round-trip mismatch")
    return surahs, notice.decode("utf-8", errors="strict")


def build(spec, text_path, metadata_path, work):
    data, notice = read_translation_zip(text_path, spec)
    md = metadata_records(read_pinned(metadata_path, spec["metadata"]))
    surahs, notice_text = parse_translation(data, notice)
    require(len(surahs) == 114 and sum(map(len, surahs)) == 6236, "wrong translation coverage")
    work.mkdir(parents=True, exist_ok=True)
    records, entries = [], []
    for identity, ayahs in zip(md, surahs):
        number = identity["surah"]
        payload = {"schemaVersion": 1, "edition": EDITION, "language": "en", "surah": number,
                   "kind": "translation-of-meanings", "sourceLink": spec["sourceLink"],
                   "sourceNotice": notice_text, "attribution": spec["attribution"], "ayahs": ayahs}
        name = f"{EDITION}_{number:03}.json"
        record = put(work, name, json_bytes(payload))
        records.append(record)
        entries.append({**identity, "text": {"url": URL + name,
                                           "sha256": record["sha256"], "bytes": record["bytes"]},
                        "audio": None, "timing": None})
    edition = {k: spec[k] for k in ("id", "language", "name", "kind", "license", "sourceUrl",
                                     "licenseUrl", "licenseDeed", "sourceLink", "sourceSha256",
                                     "sourceMemberSha256", "updated", "translator", "attribution")}
    edition["sourceNotice"] = notice_text
    manifest = {"schemaVersion": 1, "edition": edition, "metadata": spec["metadata"],
                "narration": {"mode": "device-tts", "language": "en", "kind": "translation-narration"},
                "surahs": entries}
    records.append(put(work, "chapters.json", json_bytes(manifest)))
    require(set(p.name for p in work.iterdir()) == {r["name"] for r in records}
            and len(records) == 115, "unexpected translation asset inventory")
    print("Verified 114 surahs and 6236 untranslated identity references with English translation wording;",
          "manifest", records[-1], flush=True)
    return records


def bundle(spec, assets, records, output):
    dictionary = {r["name"]: (assets / r["name"]).read_text(encoding="utf-8")
                  for r in sorted(records, key=lambda x: x["name"])}
    for record in records:
        raw = dictionary[record["name"]].encode("utf-8")
        require(len(raw) == record["bytes"] and sha(raw) == record["sha256"], "translation asset changed")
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
    print("Verified offline translation bundle", record, flush=True)


def draft(spec, api, pages, base):
    found = [r for r in pages(base + "/releases") if r.get("tag_name") == TAG]
    require(len(found) <= 1, "duplicate translation release tag")
    if found:
        require(MARKER in (found[0].get("body") or ""), "unrelated translation release")
        return found[0]
    return api("POST", base + "/releases", {
        "tag_name": TAG, "target_commitish": os.environ["GITHUB_SHA"],
        "name": "Clear Quran — Allah Edition (English translation, 2026-10-09)",
        "body": ("English translation of meanings, not Quran Arabic or Arabic recitation. "
                 "114 surahs, all 6,236 numbered source references, unchanged publisher wording. "
                 "CC BY-ND 4.0 plus publisher's explicit commercial conversion permissions. "
                 f"{spec['attribution']}\nSource: {spec['sourceLink']}\nTerms: {spec['licenseUrl']}\n"
                 "Exact notice and credit included in all text JSONs. "
                 "No prerecorded translation audio or verified timings.\n\n" + MARKER),
        "draft": True, "prerelease": False})


def publish(spec, work, records):
    from quran_release import api, pages, upload_all, BASE
    require(os.environ.get("GITHUB_REPOSITORY") == REPO, "wrong target repository")
    require(os.environ.get("GITHUB_REF") == "refs/heads/main", "publication only from main")
    require(len(records) == 115, "unexpected translation asset count")
    release = draft(spec, api, pages, BASE)
    upload_all(release, work, records)
    if release["draft"]:
        result = api("PATCH", BASE + f"/releases/{release['id']}",
                     {"draft": False, "make_latest": "false"})
        require(result.get("draft") is False and result.get("tag_name") == TAG,
                "translation publication not confirmed")
    print("Verified public translation manifest:", URL + "chapters.json", flush=True)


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
    source = args.source or args.work / "clearquran-allah-edition.zip"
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
        publish(spec, destination, records)


if __name__ == "__main__":
    main()
