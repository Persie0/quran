# English — Clear Quran Allah Edition, 2026-10-09

This is **Talal Itani's English translation of the meanings**, not the original Arabic Quran, another Arabic reading, an authoritative exegesis, or Arabic recitation. The Allah Edition wording is kept exactly as its publisher supplied it. The canonical Arabic source remains the independent Tanzil Uthmani Medina Mushaf (Hafs) release.

The publisher's [license and download page](https://clearquran.com/download/) explicitly permits commercial use, distribution, reformatting and conversion under CC BY-ND 4.0 with additional permissions, retaining words unchanged and crediting the source. Required credit: **Translation by Talal Itani, [ClearQuran.com](https://clearquran.com/)**. The original source notice is embedded verbatim in every text asset and the manifest, alongside the exact attribution and link. This is not a license for unrelated translations or recordings.

- [Exact publisher Allah Edition ZIP](https://d.clearquran.com/text/clearquran-txt-allah-edition.zip), 265,199 bytes, SHA-256 `3ca939fee6186ce06db165df29dfa2b8e66179c198f41c4924bc2e15be725876`.
- Text member `clearquran-allah-edition.txt`, 803,244 bytes, SHA-256 `138b00041d6013f2dd96e84038529044da53748e8c534942af37edd2a4ca3eb5`.
- Original notice member `_readme.txt`, 358 bytes, SHA-256 `03d5717e0d67cef794f426b3e36f5fa1d2d2ec1dfbc956222b4d892c2e8a2c2e`, exact same notice as appended to the text member. Author Talal Itani; last update October 9, 2026.
- Exactly 6,236 ordered keyed source records in 114 surahs. Every ayah identity is verified against the trusted Tanzil structure metadata and independent count sequence; every translation string is byte-reversible to the original source. No translation words are added, removed, replaced, summarized or changed in this edition.
- The Arabic original source's Bismillah convention and diacritics remain intact in its separate files; the English source's own markers and wording are preserved verbatim without adding Arabic or English prefaces.

## Immutable release and offline reader

Tag `quran-eng-clearquran-allah-20261009-text-v1`; 114 independent translation-surah JSONs and one manifest. The same schema version 1 as the Arabic reader distinguishes this edition with `kind:translation-of-meanings`, language `en`, translator and explicit attribution. Per-chapter `audio:null`, `timing:null`.

Manifest `chapters.json`: 44,267 bytes, SHA-256 `d503ec81449c170e950e46dbbaca692e54a8ba38099676d0f3eff678ab3bd133`.

Offline gzip dictionary `eng-clearquran-allah-20261009.json.gz`: 282,637 bytes, SHA-256 `266e398cbafcd83bc957dbc1e5181b0bb3d873263c53f09e7ce7eb5806797f1b`. Registry pins the compressed bundle and manifest, and each original JSON's separate bytes/hash. The app must display translation attribution and not describe device reading as Arabic Quran recitation.

```sh
python3 -m unittest discover -s tools -v
python3 tools/quran_translation.py --work work/english --bundle work/english-bundle
```

The dedicated workflow is scoped only to this English edition and its own workflow file, without modifying or retriggering Arabic release processing. It creates a draft, uploads exact assets and verifies complete inventory, SHA256 and length before publication. Manual dispatch defaults to validation only. Unrelated or nonmatching published assets are never overwritten.

## Narration and next translations

The publisher grants text/audio conversion permissions so long as wording and required credit are preserved. Optional local English text-to-speech is identified only as **translation narration**, reading the exact translation words in an available English device voice, not an authentic Arabic recitation, recording, or human-reviewed timing. No generated audio is distributed as part of this text edition.

The publisher separately provides [Allah Edition audio](https://clearquran.com/download/), including per-verse and per-surah narrations. A candidate per-verse archive is [English Allah Edition, Ollie voice](https://d.clearquran.com/natural-awais-zip/verses-ollie-allah-edition.zip); Only bounded HTTPS suffix byte ranges were fetched to inspect both publisher ZIP central directories. The surah ZIP (309,884,261 bytes) contains 114 MP3s and one README. The verse ZIP (318,347,706 bytes) contains 6,348 MP3s and one README: all 6,236 numbered ayah identities plus 112 unnumbered 000 preface files, exactly surahs 2–114 excluding surah 9. These prefaces must remain unnumbered, never extra ayah IDs. Chapter/verse filenames, sizes and CRC32 are independently indexed for a future lane. The actual spoken words, voice quality and durations are not yet verified. No full audio ZIP was downloaded, no MP3 was reuploaded and no timestamps were invented. English is included now because exact commercial translation rights and complete source were verified. Indonesian and Urdu remain the higher-priority research lanes; do not infer commercial rights from conditional redistribution policies.
