# Latinum

Offline Latin to English lookup for Android 8.0 and newer. Search by title or prefix, ignoring case and macrons. Tap a linked lemma to look up its meanings. Back returns to the previous lookup.

Tap the class name below a headword to expand its tables. The captions use Wiktionary’s inflection classes and verb subtypes. For example, faciō shows **Third (-iō variant) conjugation, suppletive**. Use the dropdown for gender, mood and voice, or non-finite forms. For an inflected form, follow **Look up** to its lemma first.

## Build

Use JDK 17 or 21, Android SDK 35 and Python 3.10+. Set ANDROID_HOME or configure sdk.dir in local.properties. Run from the project root in PowerShell. Skip the Python generation steps when the SQLite asset is already available.

    python tools/extract.py enwiktionary-20261201-pages-articles-multistream.xml.bz2
    python tools/dictionary.py
    python -m pip install lupa==2.9
    python tools/modules.py enwiktionary-20261201-pages-articles-multistream.xml.bz2 enwiktionary-20261201-pages-articles-multistream-index.txt.bz2
    python tools/generate.py
    python tools/tables.py
    .\gradlew.bat assembleDebug
    python tools/test_dictionary.py
    adb install -r app/build/outputs/apk/debug/app-debug.apk

The extractor scans bzip2 streams and writes title and raw Latin section pairs to build/latin.jsonl. The module extractor uses the matching index. Use a trusted dump because generation runs Lua from it. Android compresses latin.db and paradigms.db in the APK. The app copies them to private storage on first launch (about 170 MiB total). Change the private database version in Dictionary.java when replacing the data and update the About text.

## Scope and attribution

Adapted from [English Wiktionary](https://en.wiktionary.org/) contributors, 2026-12-01 pages-articles multistream dump. Dictionary content is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). For each original title, see https://en.wiktionary.org/wiki/TITLE#Latin and its page history.

The pipeline extracts numbered senses from main-namespace Latin sections. Counts include inflected forms. Entries lacking usable senses, redirects without Latin sections, etymologies and examples are omitted.

The build uses the dump's Module:la-verb, Module:la-verb/data, Module:la-nominal, Module:la-noun/data, Module:la-adj/data and Module:la-utilities with a limited Scribunto compatibility layer. No Lua runs on Android. The generator associates la-ndecl, la-adecl and la-conj templates with sense groups, logs generation errors in build/failures.jsonl and writes raw results to build/forms.jsonl. Unusual templates, nested markup and hand-written tables may be missing or incomplete. Variants include historical forms without individual usage notes.
