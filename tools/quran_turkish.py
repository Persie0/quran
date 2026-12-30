#!/usr/bin/env python3
"""Package the publisher's exact, conditional-license Turkish meanings and footnotes."""
import argparse
import json
import os
from pathlib import Path

from quran_text import ROOT, REPO, require, fetch, load_spec as arabic_spec
from quran_enc_packaging import build, bundle

EDITION = "tur-quranenc-rowwad-1-0-4"
TAG = f"quran-{EDITION}-text-v1"
URL = f"https://github.com/{REPO}/releases/download/{TAG}/"
MARKER = f"Managed by tools/quran_turkish.py; edition {TAG}."
SOURCE = "https://quranenc.com/downloads/sqlite/turkish_rwwad.zip"
SOURCE_PAGE = "https://quranenc.com/en/browse/turkish_rwwad"
LICENSE_URL = "https://quranenc.com/en/home/about/use-policy"
PERMISSION_URL = "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub"


def load_spec():
    s = json.loads((ROOT / "editions" / f"{EDITION}.json").read_text())
    require(s["id"] == EDITION and s["language"] == "tr" and s["kind"] == "translation-of-meanings"
            and s["license"] == "QuranEnc conditional republication terms" and s["sourceVersion"] == "1.0.4",
            "unreviewed Turkish edition identity")
    require(s["sourceUrl"] == SOURCE and s["sourceLink"] == SOURCE_PAGE and s["licenseUrl"] == LICENSE_URL
            and s["publisherPermissionUrl"] == PERMISSION_URL and s["publisher"] == "QuranEnc.com"
            and s["translator"] == "Rowwad Translation Center", "source attribution changed")
    require(s["attribution"] == "Turkish Translation — Rowwad Translation Center; publisher QuranEnc.com, v1.0.4",
            "wrong attribution")
    require(s["metadata"] == arabic_spec()["metadata"], "trusted Quran metadata pin changed")
    require(s["sourceSha256"] == "0f6a64a83e01497c77fe72892af15353b85d97af6c4aa9550db2cc69e9690f2e"
            and s["sourceBytes"] == 447724 and s["sourceMember"] == "turkish_rwwad.sqlite"
            and s["sourceMemberBytes"] == 1048576
            and s["sourceMemberSha256"] == "577ab9743a9cfae3235bc2393ed85cf3133c39c29bb32d16c7dc733a4d68d89e"
            and s["sourceRowSha256"] == "24c510fa2608e10ea90640e1a49114e3e30fa87835de3560fca15c00c94b595d"
            and s["sourceFootnoteCount"] == 29, "unreviewed source pin")
    require(s["textDirection"] == "ltr", "wrong Turkish text direction")
    return s


def publish(spec,output,records):
    from quran_release import api,pages,upload_all,BASE
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/main",
            "publication only from intended main")
    require(len(records)==115,"incorrect release asset count")
    found=[r for r in pages(BASE+"/releases") if r.get("tag_name")==TAG]
    require(len(found)<=1,"duplicate Turkish release")
    if found:
        release=found[0]
        require(MARKER in (release.get("body") or ""),"unrelated Turkish release")
    else:
        release=api("POST",BASE+"/releases",{"tag_name":TAG,"target_commitish":os.environ["GITHUB_SHA"],
                    "name":"Quran Turkish translation — Rowwad Translation Center (QuranEnc v1.0.4)",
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
    source=args.source or args.work/"turkish-rowwad.zip"
    metadata=args.metadata or args.work/"quran-data.xml"
    if args.source is None:
        fetch(source,spec)
    if args.metadata is None:
        fetch(metadata,spec["metadata"])
    output=args.work/"assets"
    records=build(spec,source,metadata,output)
    require(records[-1]["bytes"] == 44347 and records[-1]["sha256"] ==
            "3087448d5f7e95adf41cd78123900dac72c235397a9369cdb5b1231b9ebfc127",
            "Turkish manifest differs from reviewed release")
    if args.bundle:
        bundle(spec,output,records,args.bundle)
    if args.publish:
        publish(spec,output,records)


if __name__=="__main__":
    main()
