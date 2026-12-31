#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Malayalam meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "mal-quranenc-kunhi-1-0-3"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_malayalam.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/malayalam_kunhi.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/malayalam_kunhi"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "ml" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.3",
            "unreviewed Malayalam edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Abdul Hamid Haidar Al-Madani and Kunhi Muhammad", "source attribution changed")
    require(s["attribution"] == "Malayalam Translation — Abdul Hamid Haidar Al-Madani and Kunhi Muhammad; publisher QuranEnc.com, v1.0.3",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "6a9c2ee673225af666a7a322126289455b0029646f553d7a12d03391d6d5acc7"
            and s["sourceBytes"] == 1195317 and s["sourceMember"] == "malayalam_kunhi.sqlite"
            and s["sourceMemberBytes"] == 4390912
            and s["sourceMemberSha256"] == "5f737cb1ab41d99af57dd4ebab8824de1a2a33261775341dc0ff5fc845bad64d"
            and s["sourceRowSha256"] == "3cfb470d2bfe1b90a02f11f3bb514b119dec0841e547ea46a62d93464bc21fe1"
            and s["sourceFootnoteCount"] == 1305, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Malayalam text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Malayalam release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Malayalam release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Malayalam translation — Abdul Hamid Haidar Al-Madani and Kunhi Muhammad (QuranEnc v1.0.3)",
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
    source=args.source or args.work/"malayalam-kunhi.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44515 and records[-1]["sha256"] ==
            "d06599cddf9b1988e29d4bd5490b44a7ecc24349df69479c850eb54452c5cbb1",
            "Malayalam manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
