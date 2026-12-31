#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Tamil meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "tam-quranenc-omar-1-0-4"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_tamil.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/tamil_omar.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/tamil_omar"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "ta" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.4",
            "unreviewed Tamil edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Shaykh Omar Sharif ibn Abdussalam", "source attribution changed")
    require(s["attribution"] == "Tamil Translation — Shaykh Omar Sharif ibn Abdussalam; publisher QuranEnc.com, v1.0.4",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "2338471e800d43fcd744af1b1bad3389eebd899204d4d7d5c1374e68498f6cec"
            and s["sourceBytes"] == 1007348 and s["sourceMember"] == "tamil_omar.sqlite"
            and s["sourceMemberBytes"] == 3702784
            and s["sourceMemberSha256"] == "3ce6f1e9674ef35c3355ab30d590a6979dc2648f35a8ebcad83cfe67088372ef"
            and s["sourceRowSha256"] == "92ae4f78a0d1db1fdbedc157e3310de4fff8cb4f95cee2626ab6c5e6b3a0e76b"
            and s["sourceFootnoteCount"] == 13, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Tamil text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Tamil release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Tamil release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Tamil translation — Shaykh Omar Sharif ibn Abdussalam (QuranEnc v1.0.4)",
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
    source=args.source or args.work/"tamil-omar.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44274 and records[-1]["sha256"] ==
            "d1f04cc4c1bc2e0818718718739df65f1438e6cbd4280e3c37c24521030ff6a9",
            "Tamil manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
