"""Cleans English text before it is matched against signs (PRD FR-011).

Steps: Unicode clean-up, lower-casing, expanding contractions ("don't" -> "do not"),
removing punctuation, and an optional synonym clean-up (English word -> English word).
"""

import json
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

MAX_TOKEN_LENGTH = 60

CONTRACTIONS: dict[str, str] = {
    "i'm": "i am", "you're": "you are", "we're": "we are", "they're": "they are",
    "he's": "he is", "she's": "she is", "it's": "it is", "that's": "that is",
    "what's": "what is", "where's": "where is", "who's": "who is", "there's": "there is",
    "i've": "i have", "you've": "you have", "we've": "we have", "they've": "they have",
    "i'll": "i will", "you'll": "you will", "we'll": "we will", "they'll": "they will",
    "he'll": "he will", "she'll": "she will", "it'll": "it will",
    "i'd": "i would", "you'd": "you would", "we'd": "we would", "they'd": "they would",
    "he'd": "he would", "she'd": "she would",
    "isn't": "is not", "aren't": "are not", "wasn't": "was not", "weren't": "were not",
    "don't": "do not", "doesn't": "does not", "didn't": "did not",
    "can't": "can not", "won't": "will not", "wouldn't": "would not",
    "shouldn't": "should not", "couldn't": "could not",
    "haven't": "have not", "hasn't": "has not", "hadn't": "had not",
    "let's": "let us",
}

_QUESTION_END = re.compile(r"\?[\"'\u201d\u2019)\]\s]*$")
_NOT_WORD_OR_APOSTROPHE = re.compile(r"[^\w\s']")


class NormalizerConfigError(Exception):
    """Raised when the synonyms file is missing or invalid."""


@dataclass(frozen=True)
class NormalizedText:
    text: str
    tokens: list[str]
    is_question: bool


def normalize(text: str, synonyms: Mapping[str, str] | None = None) -> NormalizedText:
    """Returns the cleaned text as a list of lower-case word tokens."""
    cleaned = unicodedata.normalize("NFKC", text)
    is_question = bool(_QUESTION_END.search(cleaned))

    cleaned = cleaned.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").lower()
    cleaned = cleaned.replace("_", " ")  # so "TEST_WAVE" and "test wave" are the same thing
    cleaned = _NOT_WORD_OR_APOSTROPHE.sub(" ", cleaned)  # hyphens, commas, etc. become spaces

    tokens: list[str] = []
    for raw in cleaned.split():
        word = raw.strip("'")
        if not word:
            continue
        if word in CONTRACTIONS:
            tokens.extend(CONTRACTIONS[word].split())
            continue
        if word.endswith("'s"):  # possessive: "teacher's" -> "teacher"
            word = word[:-2]
        word = word.replace("'", "")
        if word:
            tokens.append(word)

    if synonyms:
        tokens = [part for token in tokens for part in synonyms.get(token, token).split()]

    tokens = [token[:MAX_TOKEN_LENGTH] for token in tokens]
    return NormalizedText(text=" ".join(tokens), tokens=tokens, is_question=is_question)


def load_synonyms(path: Path | str) -> dict[str, str]:
    """Loads {word: replacement}. Keys must be single words and must not map to themselves."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise NormalizerConfigError(f"synonyms file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise NormalizerConfigError(f"synonyms file is not valid JSON: {exc}") from exc

    entries = raw.get("synonyms") if isinstance(raw, dict) else None
    if not isinstance(entries, dict):
        raise NormalizerConfigError('synonyms file must be an object with a "synonyms" object')

    result: dict[str, str] = {}
    for key, value in entries.items():
        if not isinstance(value, str):
            raise NormalizerConfigError(f"synonym {key!r} must map to text")
        clean_key = normalize(key).tokens
        clean_value = normalize(value).text
        if len(clean_key) != 1 or clean_key[0] != key:
            raise NormalizerConfigError(f"synonym key {key!r} must be one lower-case word")
        if not clean_value:
            raise NormalizerConfigError(f"synonym {key!r} maps to nothing")
        if clean_value == key:
            raise NormalizerConfigError(f"synonym {key!r} maps to itself")
        result[key] = clean_value
    return result