import json

import pytest

from app.nlp.normalizer import MAX_TOKEN_LENGTH, NormalizerConfigError, load_synonyms, normalize


def test_lowercases_and_removes_punctuation():
    assert normalize("Hello, World!").text == "hello world"


def test_expands_contractions():
    assert normalize("I'm sure, don't go").text == "i am sure do not go"
    assert normalize("can't").text == "can not"
    assert normalize("Let's go").text == "let us go"


def test_curly_apostrophes_are_handled():
    assert normalize("don\u2019t").text == "do not"


def test_possessive_is_dropped():
    assert normalize("teacher's book").text == "teacher book"


def test_hyphens_and_underscores_separate_words():
    assert normalize("thumbs-up").text == "thumbs up"
    assert normalize("TEST_WAVE").text == "test wave"


def test_collapses_whitespace_and_newlines():
    assert normalize("  a \n\t b   c ").tokens == ["a", "b", "c"]


def test_full_width_letters_are_normalized():
    assert normalize("\uff28\uff25\uff2c\uff2c\uff2f").text == "hello"


@pytest.mark.parametrize(
    "text, expected",
    [("Where is it?", True), ("Where is it", False), ('He asked "why?"', True), ("Really? Yes.", False)],
)
def test_detects_questions(text, expected):
    assert normalize(text).is_question is expected


def test_punctuation_only_gives_no_tokens():
    result = normalize("?!... ,,")
    assert result.tokens == [] and result.text == ""


def test_very_long_words_are_cut_short():
    assert len(normalize("x" * 500).tokens[0]) == MAX_TOKEN_LENGTH


def test_synonyms_replace_words_and_can_expand_to_phrases():
    assert normalize("Hop now", {"hop": "jump"}).text == "jump now"
    assert normalize("hi", {"hi": "good morning"}).tokens == ["good", "morning"]


def test_synonyms_are_applied_once_not_chained():
    assert normalize("a", {"a": "b", "b": "c"}).text == "b"


# ---- synonym file ----

def write(tmp_path, content):
    path = tmp_path / "syn.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def test_load_synonyms(tmp_path):
    assert load_synonyms(write(tmp_path, {"synonyms": {"hop": "Jump"}})) == {"hop": "jump"}


@pytest.mark.parametrize(
    "synonyms",
    [{"two words": "x"}, {"Upper": "x"}, {"a": "a"}, {"a": "!!!"}, {"a": 5}],
)
def test_bad_synonyms_are_rejected(tmp_path, synonyms):
    with pytest.raises(NormalizerConfigError):
        load_synonyms(write(tmp_path, {"synonyms": synonyms}))


def test_missing_or_broken_synonym_file(tmp_path):
    with pytest.raises(NormalizerConfigError, match="not found"):
        load_synonyms(tmp_path / "nope.json")
    broken = tmp_path / "b.json"
    broken.write_text("{ nope", encoding="utf-8")
    with pytest.raises(NormalizerConfigError, match="not valid JSON"):
        load_synonyms(broken)
    with pytest.raises(NormalizerConfigError):
        load_synonyms(write(tmp_path, {"wrong": {}}))