import json

import pytest

from app.core.config import SENTENCES_FILE, SIGNS_FILE
from app.core.loaders import build_default_translator
from app.isl.evaluate import SentenceEntry, load_sentences, main
from app.signs.dictionary import SignDictionary


@pytest.fixture(scope="module")
def translator():
    return build_default_translator(SignDictionary.from_file(SIGNS_FILE))


def test_every_test_only_sentence_gives_its_expected_glosses(translator):
    entries = [s for s in load_sentences(SENTENCES_FILE) if s.expected_glosses is not None]
    assert len(entries) >= 6
    for entry in entries:
        assert translator.translate(entry.text).glosses == entry.expected_glosses, entry.id


def test_the_eight_prd_college_sentences_are_waiting_for_an_expert():
    waiting = [s for s in load_sentences(SENTENCES_FILE) if s.reference == "awaiting_expert"]
    assert len(waiting) == 8
    assert all(s.expected_glosses is None for s in waiting)


def test_developers_cannot_fill_in_glosses_for_awaiting_sentences():
    with pytest.raises(ValueError):
        SentenceEntry.model_validate(
            {"id": "x", "text": "t", "reference": "awaiting_expert", "expected_glosses": ["A"]}
        )


def test_expert_approved_needs_glosses_and_a_name():
    with pytest.raises(ValueError):
        SentenceEntry.model_validate({"id": "x", "text": "t", "reference": "expert_approved", "expected_glosses": ["A"]})
    with pytest.raises(ValueError):
        SentenceEntry.model_validate({"id": "x", "text": "t", "reference": "expert_approved", "approved_by": "Someone"})
    SentenceEntry.model_validate(
        {"id": "x", "text": "t", "reference": "expert_approved", "expected_glosses": ["A"], "approved_by": "Someone"}
    )


def test_bad_sentence_file_is_reported(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"sentences": [{"id": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid sentence file"):
        load_sentences(path)


def test_evaluation_tool_passes_normally_and_fails_the_release_gate():
    assert main([]) == 0
    assert main(["--release"]) == 1