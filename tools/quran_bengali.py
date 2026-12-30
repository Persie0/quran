#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Bengali meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "ben-quranenc-rowwad-1-1-4"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_bengali.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/bengali_rwwad.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/bengali_rwwad"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "bn" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.1.4",
            "unreviewed Bengali edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowwad Translation Center", "source attribution changed")
    require(s["attribution"] == "Bengali Translation — Rowwad Translation Center; publisher QuranEnc.com, v1.1.4",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "ef70c08fe105acba6bdc38cf8229e9c1b020716dda0d379fa419db0593b6df3d"
            and s["sourceBytes"] == 948317 and s["sourceMember"] == "bengali_rwwad.sqlite"
            and s["sourceMemberBytes"] == 3014656
            and s["sourceMemberSha256"] == "a350a5528c7d4d6b83d7df25d7ba171ccb2b5e0a06566dc25f6e9921e387daf1"
            and s["sourceRowSha256"] == "adea28bcd25da5c075284aaed53c212dd8c96ac523a7584a0130352d6922251c"
            and s["sourceFootnoteCount"] == 1219, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Bengali text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Bengali release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Bengali release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Bengali translation — Rowwad Translation Center (QuranEnc v1.1.4)",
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
    source=args.source or args.work/"bengali-rowwad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44438 and records[-1]["sha256"] ==
            "651e011883a7d5a4a8f97ddc917da9c20b34f62c1f0c30000c3529403d5c1cc8",
            "Bengali manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
