#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Simplified Chinese meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "zh-hans-quranenc-makeen-1-0-2"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_mandarin.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/chinese_makin.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/chinese_makin"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "zh-Hans" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.2",
            "unreviewed Simplified Chinese edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Muhammad Makeen", "source attribution changed")
    require(s["attribution"] == "Simplified Chinese Translation — Muhammad Makeen; publisher QuranEnc.com, v1.0.2",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "b8bb40c522140650cd5ffb55cc8005bc801bd4c5abec5c8406a920972ec02508"
            and s["sourceBytes"] == 391893 and s["sourceMember"] == "chinese_makin.sqlite"
            and s["sourceMemberBytes"] == 917504
            and s["sourceMemberSha256"] == "669bb611de8a5b96c8824c55bd9537e8cb30e1601127d3c72d9b9abeb4beea91"
            and s["sourceRowSha256"] == "3c571a810ab491bf240f18bac8f997590147e36cfc2246f3227137807c5b216c"
            and s["sourceFootnoteCount"] == 0, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Simplified Chinese text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Simplified Chinese release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Simplified Chinese release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Simplified Chinese translation — Muhammad Makeen (QuranEnc v1.0.2)",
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
    source=args.source or args.work/"mandarin-makeen.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 45641 and records[-1]["sha256"] ==
            "f44eec3fe9a71d21e9d677329e929c0c20f3afd65dfed401a079b7b9b35ba0e2",
            "Simplified Chinese manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
