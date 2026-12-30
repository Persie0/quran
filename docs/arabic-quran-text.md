# Arabic Quran: exact Tanzil Uthmani 1.1 edition

Original Arabic, Uthmani Unicode representation of the Medina Mushaf, narration of Hafs; [script](https://tanzil.net/docs/uthmani), [reading](https://tanzil.net/docs/medina_mushaf). Tanzil's February 2021 version 1.1 source is distributed here without any changes to its actual text: no diacritic removal, normalization, added verse IDs, interpolated wording, Arabic dialect conversion, or translation.

- [Primary download](https://tanzil.net/pub/download/index.php?quranType=uthmani&outType=txt-2&marks=true&sajdah=true&tatweel=true&agree=true), exact 1,396,087 bytes, SHA-256 `6933e133dd56db778c801bf738848454e43648105a151e8d84d86a7cae39ec5f`.
- [Tanzil text license](https://tanzil.net/docs/Text_License): Creative Commons Attribution 3.0 with explicit verbatim-only conditions. Source link [Tanzil Project](https://tanzil.net/) and the source file's complete 2007–2026 copyright/terms notice are embedded *verbatim*, including trailing spaces and newlines, in each surah JSON and manifest; no replacement with the older web notice.
- [Official structure metadata](https://tanzil.net/res/text/metadata/quran-data.xml), 77,234 bytes, SHA-256 `8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a`. Its copyright is “(C) 2008-2009 Tanzil.info”, license attribute cc-by (version unspecified). Arabic, transliteration and English surah names are attributed to this metadata, not an English Quran translation.
- Precisely 114 surahs and 6,236 numbered ayahs in original source order. The per-surah count and cumulative start are verified independently against the pinned metadata and known count sequence. The [Tanzil Bismillah convention](https://tanzil.net/docs/a_note_on_bismillah) is preserved: 1:1 is Bismillah itself; the preface is encoded in the first numbered ayah line of later surahs except surah 9, including source-specific spellings in surahs 95 and 97. No extra Bismillah verse IDs are introduced.

## Release and app manifest

Immutable tag `quran-ara-tanzil-uthmani-v1-text-v1`; 114 independent surah JSONs and `chapters.json`, 115 assets total. The manifest contains schemaVersion 1, exact edition provenance/license/notice, independent metadata provenance, narration unavailable, and 114 surahs with Arabic, Latin transliteration and English titles, ayah counts, text URL/bytes/SHA-256, audio:null and timing:null. A surah file has schemaVersion, edition, language, surah, sourceLink, sourceNotice, ayahs [{ayah,text}].

Manifest `chapters.json`: 43,059 bytes, SHA-256 `f37dcce50c76a6f97b3fc17bbb8845ea8e6ae6a8984ee9d30b17274bd33b6189`.

Deterministic offline gzip dictionary `ara-tanzil-uthmani-v1.json.gz`: 316,381 bytes, SHA-256 `25e5c37d3843e112b36afe2c500a9afd6485d7ccbfcc7025a09ab6f182031543`. It maps each filename to the exact original generated JSON string, permitting local reading independent of GitHub release CORS. The registry pins manifest and bundle hashes/byte lengths; the reader must verify everything before displaying. This license requires attribution and the exact source notice in the reader, even offline.

```sh
python3 -m unittest discover -s tools -v
python3 tools/quran_text.py --work work/arabic --bundle work/arabic-bundle
```

The parser verifies pinned original source bytes and exact reversible serialization to source ayah rows plus copyright notice. The scoped workflow on main push or explicit dispatch builds exact assets locally, stages a draft, compares all GitHub-reported SHA256 and byte lengths, and only then publishes. Manual dispatch defaults to validation only. Existing unrelated/nonmatching published files are never overwritten, and only matching uploaded assets can be resumed. No recorded recitations, TTS, word or verse timings or translation assets are present in this release.
