#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Pashto meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "pus-quranenc-rowwad-1-0-1"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_pashto.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/pashto_rwwad.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/pashto_rwwad"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "ps" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.1",
            "unreviewed Pashto edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowwad Translation Center", "source attribution changed")
    require(s["attribution"] == "Pashto Translation — Rowwad Translation Center; publisher QuranEnc.com, v1.0.1",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "6e4b3954e73ddf745a17f76b77ed5c380552fb9c4ec0b21f5319335edb97facb"
            and s["sourceBytes"] == 559621 and s["sourceMember"] == "pashto_rwwad.sqlite"
            and s["sourceMemberBytes"] == 1507328
            and s["sourceMemberSha256"] == "83ef43964732332343eb209423eea8b680d0679dcd493356ebeda9cbda13ca87"
            and s["sourceRowSha256"] == "0c6efe4e9caef8b15945ff4ad9e83c2ed023fd7daa5efa83817d258700d9af1d"
            and s["sourceFootnoteCount"] == 29, "unreviewed source pin")
    require(s["textDirection"] == "rtl", "wrong Pashto text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Pashto release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Pashto release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Pashto translation — Rowwad Translation Center (QuranEnc v1.0.1)",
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
    source=args.source or args.work/"pashto-rowwad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44523 and records[-1]["sha256"] ==
            "0fe2a6769493ca3ce7ae9a7811e79effc3ac8ef9828dc38b338219b125b072f7",
            "Pashto manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
