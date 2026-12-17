"""Builds the ready-to-use objects from the data files."""

from app.core.config import RULES_FILE, SYNONYMS_FILE
from app.isl.rules import load_rules
from app.isl.translator import Translator
from app.nlp.normalizer import load_synonyms
from app.signs.dictionary import SignDictionary


def build_default_translator(dictionary: SignDictionary) -> Translator:
    return Translator(dictionary, load_rules(RULES_FILE), load_synonyms(SYNONYMS_FILE))