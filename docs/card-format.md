# Card format

A deck is a folder with a `deck.yaml` and one or more card files (`*.yaml`, each a YAML list).
Files starting with `_` are examples: checked and linted, but only built when passed by name.

## deck.yaml

```yaml
kind: project                 # project | topic | language: decides skills, commands, card types
deck: "Study Loop::Tasklog"   # Anki deck for this folder
pack: python                  # default programming language (checker, highlighting, standards addendum)
prefix: tsk                   # ids: tsk-001, tsk-002, ...
repo: "../../code/tasklog"    # project source: header and excerpt checks against it
subdecks: true                # true: <file stem> becomes a subdeck (a__b.yaml nests A::B)
check: true                   # default for all files
files:                        # per-file overrides
  tasklog_ext.yaml: {check: false}            # not compiled (third-party libraries)
  legacy.yaml: {prefix: old}                  # own id prefix for one file
  interview.yaml: {preset: slow, deck: "Interview"}   # own subdeck name / preset
order: [basics, advanced]     # file import order (= new-card order for sequential presets)
retired_ids: [tsk-007]        # deleted ids, never reused
presets:                      # Anki deck options written into the package
  default: {new_per_day: 14, order: random}
  slow: {new_per_day: 1, order: sequential, learning_steps: [1, 10], leech_fails: 5}
  # optional per preset: name (shown in Anki), conf_id (keep an existing options group)
note_types:                   # keep a note type Anki renumbered on import (two versions of one card type)
  sentence: {id: 1798322150634, name: "Sentence Card+"}
guid: id                      # id (default) | legacy-kata (front-text GUIDs, for migration)
guid_namespace: asl-id        # GUID = hash(namespace, id): renaming decks/folders is safe; never reuse ids
```

## Card types

Common fields: `id` (stable, drives the Anki GUID), `std` (standards version it was written
under), `source`, `tags`, `pack` (override the deck's pack), `check: false`, `guid` (frozen GUID
from a migration), `lint_allow: ["literal"]`. A web address in `source` becomes a clickable link.

**code** (default): type the gap into an editor; on flip, lines that differ from the solution turn red.

```yaml
- id: tsk-001
  instruction: |    # observable behaviour + every literal the solution produces
  starter: |        # pre-filled editor content (the context frame, one gap)
  solution: |       # identical lines + the gap filled
  notes: |          # back side: the why
  tests: |          # asserts, run by `asl check` against the solution
  walkthrough: |    # optional step-through on the back (see rust-lang-kata)
```

**concept**: recall, then flip. The `**bold lead**` is what you grade yourself against.
`$math$`, `![[image.png]]` and a `[[Note]]` source work as in cloze cards (below).

```yaml
- id: tsk-003
  type: concept
  question: |       # code the question is about goes here, indented 4 spaces
  answer: |
    **Bold lead.** One or two sentences of detail.
  code: |           # optional, back side only, run by `asl check`
```

**timeline**: steps of a real flow, written in the right order; the build shuffles them (stable per
id), labels them A–E and makes the order the answer.

```yaml
- id: tsk-004
  type: timeline
  question: "Order what happens when save() runs:"
  steps: [first, second, third, fourth]
  detail: "One line on threads / who calls what."
```

**cloze**: facts from a vault note. Every `{{gap}}` becomes its own card; the other gaps stay
visible. `{{answer::hint}}` adds a hint, `{{c2::a}} … {{c2::b}}` asks two gaps on one card.
`$math$` renders (MathJax), `[[Note#Section]]` shows as `Note › Section`, `![[image.png]]` embeds
(found next to the card file or anywhere in the vault; a book's figures: `asl sources --read` and
`asl prompt` save a PDF part's images to the deck's `figures/` folder, embedded as
`![[figures/<file>]]`).

```yaml
- id: tsk-006
  type: cloze
  text: |           # 2–5 gaps; gap the name too, and Anki also asks facts → name
    {{Atomic write}}: write a {{temp file}} in the target's folder, then swap it in with {{`os.replace`}}.
  extra: |          # optional, back side only
  hook: |           # optional mnemonic / scene / acronym, back side only
  source: "[[Atomic file writes#How it works]]"
```

**sentence** (language decks, `asl lang draft` writes them): listen to a native line (audio +
screenshot, no text), flip to the line with readings and **one** target word glossed.
`text` keeps furigana as `漢字[かんじ]` and marks the target with `**…**`; `audio`/`image` are
file names in the deck's `media_dir`. See [language cards](https://github.com/yungselm/agentic-studying-loop/blob/master/docs/language-cards.md).

```yaml
- id: ja-003
  type: sentence
  text: "ずっと こっちの 軽井沢[かるいざわ]に ** 住[す]ん**でます"
  word: "住む"
  reading: "すむ"
  gloss: "wohnen"                 # the sense used in this line
  translation: "Ich **wohne** schon lange hier in Karuizawa"   # whole line, folded on the back
  audio: "Terrace_House_OND_1_0.13.03.866-0.13.06.327.mp3"
  image: "Terrace_House_OND_1_0.13.05.097.jpg"
  line: th1-0249                  # lines/<source>.tsv; delete the card to reject the line
  source: "Terrace House OND 1 · 00:13:03"
  grammar: ["[[ている]]"]          # optional: grammar notes, shown folded
```

**grammar** (language decks): the Game Gengo layout. A Listening card, plus a Reading card
unless `cards: [listen]` (deck.yaml or per file); the back shows the whole translation.

```yaml
- id: jag-001
  type: grammar
  text: "こんなところで ** 死[し]んじゃダメ**なんです"
  grammar: じゃだめ
  meaning: must not do (spoken)
  translation: "You **must not** die in a place like this!"
  note: "[[じゃだめ]]"            # optional vault note; link: optional URL
  audio: "clip.mp3"
  image: "clip.jpg"               # optional (TTS fallback has none)
```

## Project decks

A deck with `repo:` or a `profile.md` gets extra `asl lint` checks: every code section starts
with a location header whose path and role match `profile.md`; unchecked cards' code appears
verbatim and in order in the repo file the header names (`...` elisions and `uses:` hints
excepted); every card has an `Overview.md` row and a `std:`; `source: "<file> → <name>"` still
exists in the repo. `asl fix` adds missing ids, `std:` and index rows.

## Text formatting

`backticks` → inline code, `**bold**` → bold. Line breaks and indentation are kept.

## Tags added by the build

`asl::id::<id>`, `asl::std::v<N>`, `asl::type::<type>` (and `asl::hook`): `asl stats` uses them to map review data
back to cards and to compare standards versions.
