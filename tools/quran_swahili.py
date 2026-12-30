#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Swahili meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "swa-quranenc-rowad-1-0-6"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_swahili.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/swahili_rwwad.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/swahili_rwwad"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "sw" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.6",
            "unreviewed Swahili edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowad Translation Center", "source attribution changed")
    require(s["attribution"] == "Swahili Translation — Rowad Translation Center; publisher QuranEnc.com, v1.0.6",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "df8e392e9a6e3d62040dbd39e9237ff66e5d01ee4890909d140afcc0f19191d5"
            and s["sourceBytes"] == 397854 and s["sourceMember"] == "swahili_rwwad.sqlite"
            and s["sourceMemberBytes"] == 983040
            and s["sourceMemberSha256"] == "75dc880193f847278e53dc436dee5802c475a0997078f1501db57ad51bb4be00"
            and s["sourceRowSha256"] == "77ed2ea368337adcf52a35a668989bfd9fdd3181bd2f3aa1242a433967d6cda2"
            and s["sourceFootnoteCount"] == 55, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Swahili text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Swahili release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Swahili release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Swahili translation — Rowad Translation Center (QuranEnc v1.0.6)",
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
    source=args.source or args.work/"swahili-rowad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44229 and records[-1]["sha256"] ==
            "7d587ce0d29cb54339f8d07db4af8d03375cfec58e5dcadcb0336289e6f1b0a7",
            "Swahili manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
