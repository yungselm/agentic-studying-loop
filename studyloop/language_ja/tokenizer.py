# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 yungselm. Noncommercial use only; do not copy into other projects. See LICENSE.
"""Japanese text: the UniDic tokenizer (fugashi), kana and furigana."""
from __future__ import annotations

import re
from functools import cache

from studyloop.language.vocabulary.tokens import Token, mark_target


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s or "")


def _kanji(c: str) -> bool:
    return "㐀" <= c <= "鿿" or c in "々〆ヶ"


def ruby(surface: str, kana: str) -> str:
    """Anki furigana for one token: 住んで + すんで -> ' 住[す]んで' (kana around the kanji stay
    outside the brackets; the space marks where the kanji base starts and is not shown)."""
    if not kana or not any(_kanji(c) for c in surface):
        return surface
    i = 0
    while i < min(len(surface), len(kana)) and not _kanji(surface[i]) and hira(surface[i]) == kana[i]:
        i += 1
    j = 0
    while (j < min(len(surface), len(kana)) - i and not _kanji(surface[-1 - j])
           and hira(surface[-1 - j]) == kana[-1 - j]):
        j += 1
    base, rt = surface[i:len(surface) - j], kana[i:len(kana) - j]
    if not rt or hira(base) == rt:
        return surface
    return f"{surface[:i]} {base}[{rt}]{surface[len(surface) - j:]}"


def furigana(tokens: list[Token], target_key: str | None = None) -> str:
    """The text with readings (`軽井沢[かるいざわ]`) and the target word's tokens in `**…**`."""
    return mark_target(tokens, target_key, lambda t: ruby(t.surface, t.kana))


_LATIN = re.compile(r"^[A-Za-z0-9Ａ-Ｚａ-ｚ０-９'’.\-]+$")
# emoticon parts UniDic reads as words: the ﾉ and д of ヽ(´Д`；)ﾉ (a lone half-width kana, or
# letters that are neither Japanese nor Latin)
_JAPANESE = re.compile(r"[ぁ-ゖァ-ヺ㐀-鿿々〆]|[ｦ-ﾟ]{2}")
_FUNCTION_POS = {"助詞", "助動詞", "補助記号", "記号", "空白", "接頭辞", "接尾辞"}


class UnidicTokenizer:
    def __init__(self) -> None:
        try:
            import fugashi
        except ImportError as e:
            raise SystemExit("Japanese needs the `lang-ja` install: "
                             'pip install "agentic-studying-loop[lang-ja]"') from e
        self._tagger = fugashi.Tagger()

    def __call__(self, text: str) -> list[Token]:
        out = []
        for w in self._tagger(text):
            f = w.feature
            pos1, pos2 = f.pos1 or "", f.pos2 or ""
            lemma = (f.lemma or w.surface).split("-")[0]
            word = f.orthBase or w.surface
            # unconjugated: the reading heard here (私 → わたし, not the lemma's わたくし)
            reading = hira((f.kana if w.surface == word else None) or f.kanaBase or f.lForm or "")
            if pos1 in _FUNCTION_POS:
                kind = "function"
            elif pos1 == "感動詞":
                kind = "filler"
            elif pos2 == "固有名詞" or _LATIN.match(w.surface):
                kind = "name"
            elif pos2 == "数詞":
                kind = "number"
            elif not _JAPANESE.search(w.surface):
                kind = "function"
            else:
                kind = "word"
            out.append(Token(w.surface, f"{lemma}|{hira(f.lForm or '')}", word, reading, kind,
                             hira(f.kana or ""), w.white_space or "", pos1, pos2))
        return out

    @cache  # noqa: B019  (one tokenizer per run)
    def key_for(self, word: str) -> str | None:
        """Lexeme key of a dictionary word (from Vocabulary.md or a gloss)."""
        toks = [t for t in self(word) if t.kind == "word"]
        return toks[0].key if toks else None
