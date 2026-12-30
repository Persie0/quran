#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Uzbek meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "uzb-quranenc-rowwad-1-0-5"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_uzbek.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/uzbek_rwwad.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/uzbek_rwwad"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "uz" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.5",
            "unreviewed Uzbek edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowwad Translation Center", "source attribution changed")
    require(s["attribution"] == "Uzbek Translation — Rowwad Translation Center; publisher QuranEnc.com, v1.0.5",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "94aba3c8c7f17dd9c833d128b506218e12185943e9c870261a2896ffefe8fa94"
            and s["sourceBytes"] == 539063 and s["sourceMember"] == "uzbek_rwwad.sqlite"
            and s["sourceMemberBytes"] == 1638400
            and s["sourceMemberSha256"] == "4d371173d38706ce745dc3b09053fbcf032e2e1c9a908172f2a190c749ee768d"
            and s["sourceRowSha256"] == "714535ce8a64b6793d62e43b2b7635122c902bc7305588383005b015fcf10b43"
            and s["sourceFootnoteCount"] == 0, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Uzbek text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Uzbek release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Uzbek release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Uzbek translation — Rowwad Translation Center (QuranEnc v1.0.5)",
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
    source=args.source or args.work/"uzbek-rowwad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44624 and records[-1]["sha256"] ==
            "71713ea6de5f961d82e030990b6cb35eee8644c4f510926ea00c3124ee3da088",
            "Uzbek manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
