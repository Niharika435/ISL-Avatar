"""English text -> gloss sequence (PRD FR-011, FR-012, FR-013, FR-014).

Pipeline: normalize -> match multi-word phrases (longest first) -> drop function words
-> pass unknown words through visibly -> apply reorder rules.

Nothing here invents a sign: a word with no sign is reported as unknown, never guessed.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel

from app.nlp.normalizer import normalize
from app.signs.dictionary import SignDictionary

from .rules import GrammarRules


class TranslatorConfigError(Exception):
    """Raised when the dictionary, rules and synonyms contradict each other."""


class GlossItem(BaseModel):
    kind: Literal["sign", "unknown"]
    gloss: str  # for "unknown", the upper-cased word, which can never match a real sign
    source: str  # the English words this came from


class TranslationResult(BaseModel):
    original_text: str
    normalized_text: str
    is_question: bool
    items: list[GlossItem]
    glosses: list[str]  # every item's gloss, in order (unknown words included so they show up as markers)
    dropped_words: list[str]
    unknown_words: list[str]
    rules_applied: list[str]
    rules_validated: bool
    fully_supported: bool


class Translator:
    def __init__(self, dictionary: SignDictionary, rules: GrammarRules, synonyms: Mapping[str, str] | None = None):
        self._rules = rules
        self._synonyms = dict(synonyms or {})
        self._drop = set(rules.drop_words)
        self._index: dict[tuple[str, ...], str] = {}

        for gloss in dictionary.glosses():
            record = dictionary.get_by_gloss(gloss)
            if record is None:
                continue
            triggers = {gloss.lower().replace("_", " "), *record.phrase_variants}
            for trigger in triggers:
                key = tuple(normalize(trigger).tokens)
                if not key:
                    raise TranslatorConfigError(f"sign {gloss}: phrase {trigger!r} has no words")
                existing = self._index.get(key)
                if existing is not None and existing != gloss:
                    raise TranslatorConfigError(
                        f"the phrase {' '.join(key)!r} is claimed by two signs: {existing} and {gloss}"
                    )
                self._index[key] = gloss
        self._max_phrase_length = max((len(key) for key in self._index), default=1)

        for word in self._synonyms:
            if (word,) in self._index:
                raise TranslatorConfigError(f"synonym {word!r} is also a sign trigger, which would be ambiguous")
            if word in self._drop:
                raise TranslatorConfigError(f"synonym {word!r} is also a dropped word")

        for rule in rules.reorder:
            for gloss in rule.glosses:
                if dictionary.get_by_gloss(gloss) is None:
                    raise TranslatorConfigError(f"rule {rule.id!r} refers to unknown gloss {gloss!r}")

    def translate(self, text: str) -> TranslationResult:
        normalized = normalize(text, self._synonyms)
        tokens = normalized.tokens

        items: list[GlossItem] = []
        dropped: list[str] = []
        i = 0
        while i < len(tokens):
            matched = False
            for length in range(min(self._max_phrase_length, len(tokens) - i), 0, -1):
                key = tuple(tokens[i : i + length])
                gloss = self._index.get(key)
                if gloss is not None:
                    items.append(GlossItem(kind="sign", gloss=gloss, source=" ".join(key)))
                    i += length
                    matched = True
                    break
            if matched:
                continue

            token = tokens[i]
            if token in self._drop:
                dropped.append(token)
            else:
                items.append(GlossItem(kind="unknown", gloss=token.upper(), source=token))
            i += 1

        rules_applied: list[str] = []
        for rule in self._rules.reorder:
            targets = set(rule.glosses)
            chosen = [it for it in items if it.kind == "sign" and it.gloss in targets]
            rest = [it for it in items if not (it.kind == "sign" and it.gloss in targets)]
            reordered = chosen + rest if rule.type == "move_to_front" else rest + chosen
            if [it.gloss for it in reordered] != [it.gloss for it in items]:
                rules_applied.append(rule.id)
            items = reordered

        unknown_words = [it.source for it in items if it.kind == "unknown"]
        has_sign = any(it.kind == "sign" for it in items)
        return TranslationResult(
            original_text=text,
            normalized_text=normalized.text,
            is_question=normalized.is_question,
            items=items,
            glosses=[it.gloss for it in items],
            dropped_words=dropped,
            unknown_words=unknown_words,
            rules_applied=rules_applied,
            rules_validated=self._rules.rules_validated,
            fully_supported=has_sign and not unknown_words,
        )