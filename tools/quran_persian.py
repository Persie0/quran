#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Persian meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "fas-quranenc-rowwad-1-1-3"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_persian.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/persian_ih.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/persian_ih"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "fa" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.1.3",
            "unreviewed Persian edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowwad Translation Center", "source attribution changed")
    require(s["attribution"] == "Persian Translation — Rowwad Translation Center; publisher QuranEnc.com, v1.1.3",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "b3b6151c03cca32a2e19443dd2a798471deb0c65c4cb452e67b5261aa67370dd"
            and s["sourceBytes"] == 634320 and s["sourceMember"] == "persian_ih.sqlite"
            and s["sourceMemberBytes"] == 1769472
            and s["sourceMemberSha256"] == "937cc090d78fd93be80802d2ac7bfe91a6dc179996635eea2e6c6fd0227da365"
            and s["sourceRowSha256"] == "60cbf0237fbe3fb62d7d4895667793432e7a90a9f3310928f5d0041d975e1c80"
            and s["sourceFootnoteCount"] == 0, "unreviewed source pin")
    require(s["textDirection"] == "rtl", "wrong Persian text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Persian release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Persian release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Persian translation — Rowwad Translation Center (QuranEnc v1.1.3)",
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
    source=args.source or args.work/"persian-rowwad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44393 and records[-1]["sha256"] ==
            "844a8cd11561d113c2e21b797118b8274ea26377a478970650d4c1f21bd0184a",
            "Persian manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
