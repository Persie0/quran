#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Somali meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "som-quranenc-yaqoub-1-0-28"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_somali.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/somali_yacob.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/somali_yacob"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "so" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.28",
            "unreviewed Somali edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Abdullah Hasan Yaqoub", "source attribution changed")
    require(s["attribution"] == "Somali Translation — Abdullah Hasan Yaqoub; publisher QuranEnc.com, v1.0.28",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "ed28ee5fbabb986c64e29350a0bc93927bc7f3aa33b5306654fa6b9c1a77956f"
            and s["sourceBytes"] == 539853 and s["sourceMember"] == "somali_yacob.sqlite"
            and s["sourceMemberBytes"] == 1245184
            and s["sourceMemberSha256"] == "f76874f09973ccbcda34d51b4b01e8c195378423acf102751940c3f9fb3a3295"
            and s["sourceRowSha256"] == "8f3657309f4f90e90097813acd492e067d5e2d483265199c5ec851d7337dca2e"
            and s["sourceFootnoteCount"] == 1137, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Somali text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Somali release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Somali release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Somali translation — Abdullah Hasan Yaqoub (QuranEnc v1.0.28)",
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
    source=args.source or args.work/"somali-yaqoub.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44582 and records[-1]["sha256"] ==
            "f52df57f380aa5751c6bef32c9089541123d3891e4ce15ad674e2f5a771a5b15",
            "Somali manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
