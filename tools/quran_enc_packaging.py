"""Shared QuranEnc translation packaging using the reviewed SQLite source parser."""
import gzip
import json
from quran_text import REPO, require, sha, json_bytes, read_pinned, metadata_records, put
from quran_indonesian import read_source, validate_rows

def build(spec,source,metadata_path,output):
    edition, language = spec["id"], spec["language"]
    url = f"https://github.com/{REPO}/releases/download/quran-{edition}-text-v1/"
    rows=read_source(spec,source)
    surahs=validate_rows(rows)
    md=metadata_records(read_pinned(metadata_path,spec["metadata"]))
    require(len(md)==len(surahs)==114, "metadata coverage mismatch")
    output.mkdir(parents=True,exist_ok=True)
    records, entries = [], []
    for identity,ayahs in zip(md,surahs):
        n = identity["surah"]
        payload={"schemaVersion":1,"edition":edition,"language":language,"kind":"translation-of-meanings",
                 "surah":n,"sourceLink":spec["sourceLink"],"sourceNotice":spec["sourceNotice"],
                 "attribution":spec["attribution"],"sourceVersion":spec["sourceVersion"],"ayahs":ayahs}
        name=f"{edition}_{n:03}.json"
        r=put(output,name,json_bytes(payload))
        records.append(r)
        entries.append({**identity,"text":{"url":url+name,"sha256":r["sha256"],"bytes":r["bytes"]},
                        "audio":None,"timing":None})
    # Independently reconstruct every original row, preserving exact text, note and identity.
    inverted=[]
    for entry in entries:
        x=json.loads((output/entry["text"]["url"].split("/")[-1]).read_bytes())
        inverted.extend((a["sourceId"],x["surah"],a["ayah"],a["text"],a["footnotes"]) for a in x["ayahs"])
    require(inverted==rows,"published JSON differs from exact source rows")
    ed={k:v for k,v in spec.items() if k!="metadata"}
    manifest={"schemaVersion":1,"edition":ed,"metadata":spec["metadata"],
              "narration":{"mode":"device-tts","language":language,"kind":"translation-narration"},
              "surahs":entries}
    records.append(put(output,"chapters.json",json_bytes(manifest)))
    require(set(p.name for p in output.iterdir())=={r["name"] for r in records} and len(records)==115,
            "unexpected translation asset inventory")
    print(f"Verified 114 surahs, 6236 unchanged translation/footnote records, {spec['sourceFootnoteCount']} nonempty source footnotes",records[-1],flush=True)
    return records


def bundle(spec, assets, records, output):
    edition = spec["id"]
    url = f"https://github.com/{REPO}/releases/download/quran-{edition}-text-v1/"
    dictionary = {r["name"]: (assets/r["name"]).read_text(encoding="utf-8")
                  for r in sorted(records,key=lambda x:x["name"])}
    for r in records:
        raw = dictionary[r["name"]].encode("utf-8")
        require(len(raw)==r["bytes"] and sha(raw)==r["sha256"],"translation asset changed")
    raw=json.dumps(dictionary,ensure_ascii=False,separators=(",",":")).encode()
    compressed=gzip.compress(raw,mtime=0)
    require(gzip.decompress(compressed)==raw,"bundle integrity mismatch")
    output.mkdir(parents=True,exist_ok=True)
    name=f"{edition}.json.gz"
    record=put(output,name,compressed)
    manifest=records[-1]
    registry={k:spec[k] for k in ("id","language","name","license")}
    registry["manifest"]={"url":url+"chapters.json","sha256":manifest["sha256"],"bytes":manifest["bytes"],
                          "bundle":{"path":"scripture/"+name,"sha256":record["sha256"],"bytes":record["bytes"]}}
    put(output,f"{edition}-registry.json",json_bytes(registry))
    print("Verified offline translation bundle",record,flush=True)


