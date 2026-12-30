#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Sorani meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "ckb-quranenc-bamoki-1-1-1"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_sorani.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/kurdish_bamoki.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/kurdish_bamoki"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "ckb" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.1.1",
            "unreviewed Sorani edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Muhammad Salih Bamoki", "source attribution changed")
    require(s["attribution"] == "Central Kurdish (Sorani) Translation — Muhammad Salih Bamoki; publisher QuranEnc.com, v1.1.1",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "d76be815f7429054853cd3ccae044fd1be4082c71406978fa272c3ca38d16f15"
            and s["sourceBytes"] == 635806 and s["sourceMember"] == "kurdish_bamoki.sqlite"
            and s["sourceMemberBytes"] == 1835008
            and s["sourceMemberSha256"] == "384a6e2b634cfed5f2968e3c4d5be8645c63c03925669493c52264bb44368706"
            and s["sourceRowSha256"] == "adbb35ee105fade2184f5ab309abb798d7427dca11205fe8e8bda64bbb53506d"
            and s["sourceFootnoteCount"] == 0, "unreviewed source pin")
    require(s["textDirection"] == "rtl", "wrong Sorani text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Sorani release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Sorani release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Sorani translation — Muhammad Salih Bamoki (QuranEnc v1.1.1)",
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
    source=args.source or args.work/"sorani-bamoki.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44925 and records[-1]["sha256"] ==
            "2f6da4b66a4fa3c131c4cd717a65b111b97e6bc09718acc9df5a7da3049f6a63",
            "Sorani manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
