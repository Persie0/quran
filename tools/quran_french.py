#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license French meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "fra-quranenc-maach-1-0-6"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_french.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/french_rashid.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/french_rashid"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "fr" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.6",
            "unreviewed French edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rachid Maach", "source attribution changed")
    require(s["attribution"] == "French Translation — Rachid Maach; publisher QuranEnc.com, v1.0.6",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "91333c1919fb103b155001e4faa385819bfdef8c955ddfa3e5a9918e4d5c16e2"
            and s["sourceBytes"] == 565715 and s["sourceMember"] == "french_rashid.sqlite"
            and s["sourceMemberBytes"] == 1343488
            and s["sourceMemberSha256"] == "b880d79a0a9015bd04026a97e6c2cf072f3c548f607b197e43def3e846435d8d"
            and s["sourceRowSha256"] == "3f3f672dddcb69bcf079a06266097848a4266f89680cb0aa37df756b347d09bc"
            and s["sourceFootnoteCount"] == 1330, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong French text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate French release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated French release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran French translation — Rachid Maach (QuranEnc v1.0.6)",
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
    source=args.source or args.work/"french-maach.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44068 and records[-1]["sha256"] ==
            "dcb0789d10057e37809c2e79704ea6101a3d59d1c47b24dd2ac6c2a2197de30e",
            "French manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
