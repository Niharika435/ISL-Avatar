import pytest

from app.core.config import SIGNS_FILE
from app.core.loaders import build_default_translator
from app.isl.rules import GrammarRules
from app.isl.translator import Translator, TranslatorConfigError
from app.signs.dictionary import SignDictionary
from app.signs.models import SignRecord


def sign(gloss: str, variants: list[str] | None = None) -> SignRecord:
    return SignRecord.model_validate(
        {
            "id": gloss.lower(), "gloss": gloss, "phrase_variants": variants or [],
            "contexts": ["test"], "animation_clip": "Clip", "duration_ms": 1000,
        }
    )


def make_rules(**overrides) -> GrammarRules:
    data = {"status": "test_only", "drop_words": [], "reorder": []}
    data.update(overrides)
    return GrammarRules.model_validate(data)


def make(signs: list[SignRecord], rules: GrammarRules | None = None, synonyms: dict[str, str] | None = None) -> Translator:
    return Translator(SignDictionary(signs), rules or make_rules(), synonyms)


# ---- matching ----

def test_single_word_match_and_gloss_text_match():
    t = make([sign("HELP", ["help"]), sign("TEST_WAVE")])
    assert t.translate("Help!").glosses == ["HELP"]
    assert t.translate("test wave").glosses == ["TEST_WAVE"]   # the gloss name itself is a trigger
    assert t.translate("TEST_WAVE").glosses == ["TEST_WAVE"]


def test_longest_phrase_wins():
    t = make([sign("UP", ["up"]), sign("THUMBS", ["thumbs"]), sign("THUMBS_UP", ["thumbs up"])])
    result = t.translate("thumbs up")
    assert result.glosses == ["THUMBS_UP"]
    assert result.items[0].source == "thumbs up"


def test_a_shorter_match_is_used_when_the_long_phrase_is_incomplete():
    t = make([sign("THUMBS", ["thumbs"]), sign("THUMBS_UP", ["thumbs up"])])
    assert t.translate("thumbs down").glosses == ["THUMBS", "DOWN"]


def test_function_words_are_dropped_only_when_they_are_not_part_of_a_phrase():
    t = make([sign("THE_END", ["the end"]), sign("GO", ["go"])], make_rules(drop_words=["the"]))
    result = t.translate("the end the go")
    assert result.glosses == ["THE_END", "GO"]
    assert result.dropped_words == ["the"]


# ---- unknown words ----

def test_unknown_words_are_reported_not_guessed():
    t = make([sign("GO", ["go"])])
    result = t.translate("go fly")
    assert [i.kind for i in result.items] == ["sign", "unknown"]
    assert result.glosses == ["GO", "FLY"]
    assert result.unknown_words == ["fly"]
    assert result.fully_supported is False


def test_an_unknown_word_can_never_pass_as_a_multi_word_sign():
    # "test_wave" is read as the words "test wave", so it matches legitimately.
    # A word with no trigger stays unknown even if its upper-case form looks like a gloss.
    t = make([sign("TEST_WAVE")])
    assert t.translate("test_wave").items[0].kind == "sign"
    assert t.translate("wave").items[0].kind == "unknown"


def test_fully_supported_needs_at_least_one_sign_and_no_unknowns():
    t = make([sign("GO", ["go"])], make_rules(drop_words=["please"]))
    assert t.translate("go").fully_supported is True
    assert t.translate("please").fully_supported is False      # nothing left to sign


def test_text_that_normalizes_to_nothing_gives_an_empty_result():
    t = make([sign("GO", ["go"])])
    result = t.translate("?!...")
    assert result.items == [] and result.glosses == [] and result.fully_supported is False


def test_question_flag_is_passed_through():
    t = make([sign("GO", ["go"])])
    assert t.translate("go?").is_question is True
    assert t.translate("go").is_question is False


# ---- rules ----

def reorder(rule_id: str, kind: str, glosses: list[str]) -> dict:
    return {"id": rule_id, "type": kind, "glosses": glosses}


def test_move_to_front_and_end_keep_the_other_order():
    signs = [sign("A", ["a"]), sign("B", ["b"]), sign("C", ["c"]), sign("D", ["d"])]
    rules = make_rules(reorder=[reorder("c_first", "move_to_front", ["C"]), reorder("a_last", "move_to_end", ["A"])])
    result = make(signs, rules).translate("a b c d")
    assert result.glosses == ["C", "B", "D", "A"]
    assert result.rules_applied == ["c_first", "a_last"]


def test_rules_that_change_nothing_are_not_reported():
    signs = [sign("A", ["a"]), sign("B", ["b"])]
    rules = make_rules(reorder=[reorder("a_first", "move_to_front", ["A"])])
    assert make(signs, rules).translate("a b").rules_applied == []


def test_reordering_leaves_unknown_words_in_the_list():
    signs = [sign("A", ["a"]), sign("B", ["b"])]
    rules = make_rules(reorder=[reorder("b_first", "move_to_front", ["B"])])
    result = make(signs, rules).translate("a zzz b")
    assert result.glosses == ["B", "A", "ZZZ"]


def test_rules_validated_flag_follows_the_rules_status():
    signs = [sign("A", ["a"])]
    assert make(signs).translate("a").rules_validated is False
    validated = make_rules(status="expert_validated", validated_by="Expert Name")
    assert make(signs, validated).translate("a").rules_validated is True


def test_synonyms_are_applied_before_matching():
    t = make([sign("JUMP", ["jump"])], synonyms={"hop": "jump"})
    assert t.translate("hop").glosses == ["JUMP"]


# ---- configuration conflicts ----

def test_two_signs_claiming_the_same_phrase_is_an_error():
    with pytest.raises(TranslatorConfigError, match="claimed by two signs"):
        make([sign("A", ["same"]), sign("B", ["same"])])


def test_synonym_that_is_also_a_trigger_is_an_error():
    with pytest.raises(TranslatorConfigError, match="ambiguous"):
        make([sign("JUMP", ["jump", "hop"])], synonyms={"hop": "jump"})


def test_synonym_that_is_also_a_dropped_word_is_an_error():
    with pytest.raises(TranslatorConfigError, match="dropped word"):
        make([sign("A", ["a"])], make_rules(drop_words=["hop"]), {"hop": "jump"})


def test_rule_pointing_at_an_unknown_gloss_is_an_error():
    rules = make_rules(reorder=[reorder("r", "move_to_end", ["NOPE"])])
    with pytest.raises(TranslatorConfigError, match="unknown gloss"):
        make([sign("A", ["a"])], rules)


def test_phrase_variants_are_checked_by_the_sign_model():
    with pytest.raises(ValueError):
        sign("A", ["   "])


# ---- the real data ----

@pytest.fixture(scope="module")
def real() -> Translator:
    return build_default_translator(SignDictionary.from_file(SIGNS_FILE))


def test_real_data_builds_without_conflicts(real):
    assert real.translate("wave").glosses == ["TEST_WAVE"]


def test_real_example_with_phrase_dropped_words_and_reordering(real):
    result = real.translate("Please wave and then thumbs up!")
    assert result.glosses == ["TEST_WAVE", "TEST_THUMBS_UP"]
    assert result.dropped_words == ["please", "and", "then"]
    assert result.fully_supported is True
    assert result.rules_validated is False


def test_prd_college_sentences_are_not_pretended_to_be_supported(real):
    for text in ["I need help.", "Where is the classroom?", "I need water.", "I am not feeling well."]:
        assert real.translate(text).fully_supported is False, text