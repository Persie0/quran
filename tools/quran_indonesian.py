#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Indonesian meanings and footnotes."""
import argparse
import gzip
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zipfile

from quran_text import ROOT, REPO, COUNTS, require, sha, json_bytes, read_pinned
from quran_text import metadata_records, put, fetch, load_spec as arabic_spec

EDITION = "ind-quranenc-affairs-1-0-1"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_indonesian.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/indonesian_affairs.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/indonesian_affairs"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "id" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.1",
            "unreviewed Indonesian edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Ministry of Religious Affairs, Indonesia", "source attribution changed")
    require(s["attribution"] == "Indonesian Translation — Ministry of Religious Affairs; publisher QuranEnc.com, v1.0.1",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "9e89315bbe8f5a5c5c9a72a4da174ccdee28a630fdaf11dfa01a4c8ae424ea0a"
            and s["sourceBytes"] == 531266 and s["sourceMember"] == "indonesian_affairs.sqlite"
            and s["sourceMemberBytes"] == 1409024
            and s["sourceMemberSha256"] == "948f7c94943c55e3924b6a28178111a7eee9baabefb0e97a3a65534be8125103"
            and s["sourceRowSha256"] == "898d434ae6bcc53761a5b7e3e0114eed49d956b61b98bb9653b4f5f447a58d8e"
            and s["sourceFootnoteCount"] == 825, "unreviewed source pin")
    return s


def read_rows(path):
    # The source ZIP and SQLite bytes are pinned before this function in the production path.
    # No database writes/extensions/triggers; reject all schema objects beyond the reviewed table.
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failure")
        require(db.execute("SELECT type,name,tbl_name FROM sqlite_master ORDER BY name").fetchall()
                == [("table","translations","translations")], "unexpected database objects")
        columns = db.execute("PRAGMA table_info(translations)").fetchall()
        require([(v[1],v[2],v[3],v[5]) for v in columns] ==
                [("id","INTEGER",1,1),("sura","INTEGER",0,0),("aya","INTEGER",0,0),
                 ("translation","TEXT",0,0),("footnotes","TEXT",0,0)], "unexpected source table schema")
        rows = db.execute("SELECT id,sura,aya,translation,footnotes FROM translations ORDER BY id").fetchall()
    return rows


def validate_rows(rows, counts=COUNTS):
    require(len(rows) == sum(counts), "incorrect publisher row count")
    out = []
    pos = 0
    for surah,count in enumerate(counts,1):
        ayahs = []
        for ayah in range(1,count+1):
            row = rows[pos]
            require(len(row)==5, "unexpected row shape")
            source_id, s, a, content, notes = row
            require(type(source_id) is int and type(s) is int and type(a) is int
                    and (source_id,s,a)==(pos+1,surah,ayah), f"non-canonical/duplicate source identity at {pos+1}")
            require(isinstance(content,str) and bool(content.strip()) and isinstance(notes,str),
                    f"invalid original source text/footnote at {pos+1}")
            ayahs.append({"ayah": ayah, "sourceId": source_id, "text": content, "footnotes": notes})
            pos += 1
        out.append(ayahs)
    return out


def read_source(spec, path):
    read_pinned(path,spec)
    with zipfile.ZipFile(path) as a:
        infos = a.infolist()
        require(len(infos)==1 and infos[0].filename==spec["sourceMember"] and
                infos[0].file_size==spec["sourceMemberBytes"] and not infos[0].flag_bits & 1,
                "unexpected source archive member")
        raw = a.read(infos[0])
    require(len(raw)==spec["sourceMemberBytes"] and sha(raw)==spec["sourceMemberSha256"],
            "source SQLite bytes differ")
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/"source.sqlite"
        db.write_bytes(raw)
        rows=read_rows(db)
        require(db.read_bytes()==raw, "read-only SQLite bytes changed")
    require(sha(json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode())==spec["sourceRowSha256"],
            "source row hash mismatch")
    require(sum(bool(r[4]) for r in rows)==spec["sourceFootnoteCount"], "source footnote inventory differs")
    return rows


def build(spec,source,metadata_path,output):
    rows=read_source(spec,source)
    surahs=validate_rows(rows)
    md=metadata_records(read_pinned(metadata_path,spec["metadata"]))
    require(len(md)==len(surahs)==114, "metadata coverage mismatch")
    output.mkdir(parents=True,exist_ok=True)
    records, entries = [], []
    for identity,ayahs in zip(md,surahs):
        n = identity["surah"]
        payload={"schemaVersion":1,"edition":EDITION,"language":"id","kind":"translation-of-meanings",
                 "surah":n,"sourceLink":spec["sourceLink"],"sourceNotice":spec["sourceNotice"],
                 "attribution":spec["attribution"],"sourceVersion":spec["sourceVersion"],"ayahs":ayahs}
        name=f"{EDITION}_{n:03}.json"
        r=put(output,name,json_bytes(payload))
        records.append(r)
        entries.append({**identity,"text":{"url":URL+name,"sha256":r["sha256"],"bytes":r["bytes"]},
                        "audio":None,"timing":None})
    # Independently reconstruct every original row, preserving exact text, note and identity.
    inverted=[]
    for entry in entries:
        x=json.loads((output/entry["text"]["url"].split("/")[-1]).read_bytes())
        inverted.extend((a["sourceId"],x["surah"],a["ayah"],a["text"],a["footnotes"]) for a in x["ayahs"])
    require(inverted==rows,"published JSON differs from exact source rows")
    ed={k:v for k,v in spec.items() if k!="metadata"}
    manifest={"schemaVersion":1,"edition":ed,"metadata":spec["metadata"],
              "narration":{"mode":"device-tts","language":"id","kind":"translation-narration"},
              "surahs":entries}
    records.append(put(output,"chapters.json",json_bytes(manifest)))
    require(set(p.name for p in output.iterdir())=={r["name"] for r in records} and len(records)==115,
            "unexpected Indonesian asset inventory")
    print("Verified 114 surahs, 6236 unchanged translation/footnote records, 825 nonempty source footnotes",records[-1],flush=True)
    return records


def bundle(spec, assets, records, output):
    dictionary = {r["name"]: (assets/r["name"]).read_text(encoding="utf-8")
                  for r in sorted(records,key=lambda x:x["name"])}
    for r in records:
        raw = dictionary[r["name"]].encode("utf-8")
        require(len(raw)==r["bytes"] and sha(raw)==r["sha256"],"translation asset changed")
    raw=json.dumps(dictionary,ensure_ascii=False,separators=(",",":")).encode()
    compressed=gzip.compress(raw,mtime=0)
    require(gzip.decompress(compressed)==raw,"bundle integrity mismatch")
    output.mkdir(parents=True,exist_ok=True)
    name=f"{EDITION}.json.gz"
    record=put(output,name,compressed)
    manifest=records[-1]
    registry={k:spec[k] for k in ("id","language","name","license")}
    registry["manifest"]={"url":URL+"chapters.json","sha256":manifest["sha256"],"bytes":manifest["bytes"],
                          "bundle":{"path":"scripture/"+name,"sha256":record["sha256"],"bytes":record["bytes"]}}
    put(output,f"{EDITION}-registry.json",json_bytes(registry))
    print("Verified offline translation bundle",record,flush=True)


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Indonesian release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Indonesian release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Indonesian translation — Ministry of Religious Affairs (QuranEnc v1.0.1)",
                    "body":spec["sourceNotice"]+"\nSource: "+SOURCE_PAGE+"\nTerms: "+LICENSE_URL+
                    "\nPublisher development permission: "+PERMISSION_URL+
                    "\n114 surahs; 6236 exact numbered translation records with preserved footnotes. No prerecorded audio or timing.\n\n"+MARKER,
                    "draft":True,"prerelease":False})
    upload_all(release,output,records)
    if release["draft"]:
        result=api("PATCH",BASE+f"/releases/{release['id']}",{"draft":False,"make_latest":"false"})
        require(result.get("draft") is False and result.get("tag_name")==TAG,"publication not confirmed")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--metadata",type=Path)
    parser.add_argument("--bundle",type=Path)
    parser.add_argument("--publish",action="store_true")
    args=parser.parse_args()
    spec=load_spec()
    args.work.mkdir(parents=True,exist_ok=True)
    source=args.source or args.work/"indonesian-affairs.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
