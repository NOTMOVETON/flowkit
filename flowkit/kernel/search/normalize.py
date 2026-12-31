"""Bring Russian and English word forms to one spelling for search by words."""

from __future__ import annotations

from dataclasses import dataclass
import re
from threading import Lock
from typing import Iterator
import unicodedata

from snowballstemmer import stemmer

from .api import SearchContext

_WORD = re.compile(r"(?:[^\W_][\u0300-\u036f]*)+")
_MARKS = re.compile(r"[\u0300-\u036f]")
_CYRILLIC = re.compile(r"[а-я]+")
_LATIN = re.compile(r"[a-z]+")
_HAS_CYRILLIC = re.compile(r"[а-яё]", re.IGNORECASE)
_HAS_LATIN = re.compile(r"[a-z]", re.IGNORECASE)
_PUNCTUATION = ".,:;!?()[]{}<>«»„“”\"'`*"
_LONG_NUMBER = 4
# Words that say nothing about the subject of a query. They stay in the index and are only left
# out of queries that have other words.
_STOP_WORDS = frozenset("""
а без бы был была были было быть в вам вас ваш весь во вот все всего всех вы где да для до его ее если есть
еще же за зачем здесь и из или им их к как какая какие каким какими каких какого какой какую когда кого
кому которая которые который кто куда ли либо между меня мне может можно мой моя мы на над надо нам нас наш
наша не него нее нет ни них но ну нужен нужна нужно о об он она они оно от откуда очень перед по под после
почему при про с свой своя себе себя сколько со собой так такая также такие такой там те то тогда того тоже
той только том ты тут у уже чего чей чем через что чтобы эта эти это этот я
a about after all an and any are as at be been before between but by can could did do does for from had has
have he her his how i if in into is it its me my no not of on or our she should so such than that the their
them then there these they this those to was we were what when where which who whose why will with would you
your
""".split())


@dataclass(frozen=True)
class Token:
    """A normalised word and its place in the original text."""

    stem: str
    start: int
    end: int


class Normalizer:
    """Lower case, ``ё`` as ``е``, Snowball stems: Russian for Cyrillic words, English for Latin ones.

    It remembers the stems it has found, and threads may share it.
    """

    def __init__(self) -> None:
        self._russian = stemmer("russian")
        self._english = stemmer("english")
        self._stems: dict[str, str] = {}
        self._lock = Lock()  # A stemmer works on one word at a time.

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

    def query_names(self, text: str) -> list[tuple[str, ...]]:
        """Return the stems of each word that is written like an identifier or a proper name.

        Such a word has a digit among letters, ``_`` inside, a capital letter where a sentence has none, or
        Latin letters in a Cyrillic query. Long numbers count too.
        """
        cyrillic, shouted = _HAS_CYRILLIC.search(text) is not None, text == text.upper()
        names, begins = [], True
        for word in text.split():
            bare = word.strip(_PUNCTUATION)
            capitals = not shouted and any(letter.isupper() for letter in (bare[1:] if begins else bare))
            digits = sum(letter.isdigit() for letter in bare)
            if (capitals or "_" in bare or digits >= _LONG_NUMBER or (digits and any(map(str.isalpha, bare)))
                    or (cyrillic and _HAS_LATIN.search(bare))) and _plain(bare) not in _STOP_WORDS:
                names.append(tuple(token.stem for token in self.tokens(bare)))
            begins = word.endswith((".", "!", "?"))
        return [name for name in dict.fromkeys(names) if name]

    def _stem(self, word: str) -> str:
        if word not in self._stems:
            plain = _plain(word)
            with self._lock:
                if _CYRILLIC.fullmatch(plain):
                    plain = self._russian.stemWord(plain)
                elif _LATIN.fullmatch(plain):
                    plain = self._english.stemWord(plain)
            self._stems[word] = plain
        return self._stems[word]


def shared_normalizer(context: SearchContext) -> Normalizer:
    """Return the normalizer of this process, whose stems serve every search."""
    return context.kept.get("normalizer", Normalizer)


def _plain(word: str) -> str:
    return _MARKS.sub("", unicodedata.normalize("NFKC", word)).lower().replace("ё", "е")
