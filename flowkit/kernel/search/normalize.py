"""Bring Russian and English word forms to one spelling for search by words."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterator
import unicodedata

from snowballstemmer import stemmer

_WORD = re.compile(r"(?:[^\W_][\u0300-\u036f]*)+")
_MARKS = re.compile(r"[\u0300-\u036f]")
_CYRILLIC = re.compile(r"[а-я]+")
_LATIN = re.compile(r"[a-z]+")
# Words that say nothing about the subject of a query. They stay in the index and are only left
# out of queries that have other words.
_STOP_WORDS = frozenset("""
а без бы был была были было в вам вас весь во вот все всего всех вы где да для до его ее если есть
еще же за здесь и из или им их к как какая какие какой когда кто ли либо мне может мы на над наш не
него нее нет ни них но ну о об он она они оно от перед по под при про с со так также такой там те то
того тоже той только том ты у уже чего чем что чтобы эта эти это этот я
a an and any are as at be been but by can could did do does for from had has have how i if in into is
it its me my no not of on or our should so such than that the their them then there these they this
those to was we were what when where which who why will with would you your
""".split())


@dataclass(frozen=True)
class Token:
    """A normalised word and its place in the original text."""

    stem: str
    start: int
    end: int


class Normalizer:
    """Lower case, ``ё`` as ``е``, Snowball stems: Russian for Cyrillic words, English for Latin ones."""

    def __init__(self) -> None:
        self._russian = stemmer("russian")
        self._english = stemmer("english")
        self._stems: dict[str, str] = {}

    def tokens(self, text: str) -> Iterator[Token]:
        """Go through the words of a text."""
        for match in _WORD.finditer(text):
            yield Token(self._stem(match[0]), match.start(), match.end())

    def normalize(self, text: str) -> str:
        """Return the stems of a text separated by spaces."""
        return " ".join(token.stem for token in self.tokens(text))

    def query_terms(self, text: str) -> list[str]:
        """Return the different stems worth looking for."""
        words = [match[0] for match in _WORD.finditer(text)]
        telling = [word for word in words if _plain(word) not in _STOP_WORDS]
        return list(dict.fromkeys(self._stem(word) for word in telling or words))

    def _stem(self, word: str) -> str:
        if word not in self._stems:
            plain = _plain(word)
            if _CYRILLIC.fullmatch(plain):
                plain = self._russian.stemWord(plain)
            elif _LATIN.fullmatch(plain):
                plain = self._english.stemWord(plain)
            self._stems[word] = plain
        return self._stems[word]


def _plain(word: str) -> str:
    return _MARKS.sub("", unicodedata.normalize("NFKC", word)).lower().replace("ё", "е")
