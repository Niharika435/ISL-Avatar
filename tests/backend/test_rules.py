import json

import pytest

from app.core.config import RULES_FILE
from app.isl.rules import GrammarRules, RulesError, load_rules


def rules(**overrides) -> dict:
    data = {"status": "test_only", "drop_words": ["the"], "reorder": []}
    data.update(overrides)
    return data


def test_real_rules_file_loads_and_is_test_only():
    loaded = load_rules(RULES_FILE)
    assert loaded.status == "test_only"
    assert loaded.rules_validated is False


def test_expert_validated_rules_must_name_the_validator():
    with pytest.raises(ValueError):
        GrammarRules.model_validate(rules(status="expert_validated"))
    ok = GrammarRules.model_validate(rules(status="expert_validated", validated_by="Expert Name"))
    assert ok.rules_validated is True


@pytest.mark.parametrize(
    "bad",
    [
        {"drop_words": ["Two Words"]},
        {"drop_words": ["the", "the"]},
        {"drop_words": ["UPPER"]},
        {"status": "probably_fine"},
        {"unknown_field": 1},
        {"reorder": [{"id": "r", "type": "teleport", "glosses": ["A"]}]},
        {"reorder": [{"id": "r", "type": "move_to_end", "glosses": []}]},
        {"reorder": [
            {"id": "r", "type": "move_to_end", "glosses": ["A"]},
            {"id": "r", "type": "move_to_front", "glosses": ["B"]},
        ]},
    ],
)
def test_invalid_rules_are_rejected(bad):
    with pytest.raises(ValueError):
        GrammarRules.model_validate(rules(**bad))


def test_load_errors_are_clear(tmp_path):
    with pytest.raises(RulesError, match="not found"):
        load_rules(tmp_path / "nope.json")
    broken = tmp_path / "b.json"
    broken.write_text("{ nope", encoding="utf-8")
    with pytest.raises(RulesError, match="not valid JSON"):
        load_rules(broken)
    invalid = tmp_path / "i.json"
    invalid.write_text(json.dumps({"status": "nope"}), encoding="utf-8")
    with pytest.raises(RulesError, match="invalid rules file"):
        load_rules(invalid)