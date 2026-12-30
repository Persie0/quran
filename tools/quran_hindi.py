#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Hindi meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "hin-quranenc-omari-1-1-5"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_hindi.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/hindi_omari.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/hindi_omari"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "hi" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.1.5",
            "unreviewed Hindi edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Azizul Haq Al-Omari", "source attribution changed")
    require(s["attribution"] == "Hindi Translation — Azizul Haq Al-Omari; publisher QuranEnc.com, v1.1.5",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "7190900cea38aaa58babc58d4150253716923037e123e3a2470a982d3cf2300d"
            and s["sourceBytes"] == 1079899 and s["sourceMember"] == "hindi_omari.sqlite"
            and s["sourceMemberBytes"] == 3407872
            and s["sourceMemberSha256"] == "9f5208ae22da5b6af4a9be95438cf5f35e0e195a91f217aa26b336f58efed31b"
            and s["sourceRowSha256"] == "5a4d8b10af5ea14c80202cac7b6a9f17148e8857ae2ab635ba870b8f61f61909"
            and s["sourceFootnoteCount"] == 2036, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Hindi text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Hindi release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Hindi release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Hindi translation — Azizul Haq Al-Omari (QuranEnc v1.1.5)",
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
    source=args.source or args.work/"hindi-omari.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44153 and records[-1]["sha256"] ==
            "84ddaf8b1cc87dbceac8f29cc42740d290164a4072c4077f2d2cb6f6b58488d1",
            "Hindi manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
