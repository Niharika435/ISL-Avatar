
import json
from pathlib import Path

import pytest

from app.signs.dictionary import DictionaryError, SignDictionary
from app.signs.glb_clips import list_glb_clips
from app.signs.models import SignRecord

ROOT = Path(__file__).resolve().parents[2]
SIGNS_FILE = ROOT / "data" / "sign_dictionary" / "signs.json"
AVATAR_FILE = ROOT / "avatar" / "test-avatar.glb"


def make_record(**overrides) -> dict:
    record = {
        "id": "test_wave",
        "gloss": "TEST_WAVE",
        "contexts": ["test"],
        "animation_clip": "Wave",
        "duration_ms": 1000,
    }
    record.update(overrides)
    return record


def write_dictionary(tmp_path: Path, signs: list) -> Path:
    path = tmp_path / "signs.json"
    path.write_text(json.dumps({"signs": signs}), encoding="utf-8")
    return path


# ---- SignRecord ----

def test_record_defaults_to_not_validated():
    record = SignRecord.model_validate(make_record())
    assert record.validated is False
    assert record.validated_by is None


def test_validated_sign_must_name_its_validator():
    with pytest.raises(ValueError):
        SignRecord.model_validate(make_record(validated=True))

    ok = SignRecord.model_validate(
        make_record(validated=True, validated_by="Expert Name")
    )
    assert ok.validated is True


def test_record_rejects_unknown_fields():
    with pytest.raises(ValueError):
        SignRecord.model_validate(make_record(glos="TYPO"))


@pytest.mark.parametrize(
    "bad",
    [
        {"gloss": "lowercase"},
        {"duration_ms": 0},
        {"contexts": []},
        {"id": "Bad Id"},
    ],
)
def test_record_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        SignRecord.model_validate(make_record(**bad))


# ---- SignDictionary ----

def test_lookup_by_gloss_ignores_case_and_spaces(tmp_path):
    sd = SignDictionary.from_file(write_dictionary(tmp_path, [make_record()]))
    assert sd.get_by_gloss(" test_wave ").id == "test_wave"


def test_unknown_gloss_returns_none_never_a_guess(tmp_path):
    sd = SignDictionary.from_file(write_dictionary(tmp_path, [make_record()]))
    assert sd.get_by_gloss("NOT_IN_DICTIONARY") is None
    assert sd.get_by_id("nope") is None


def test_duplicate_gloss_is_rejected(tmp_path):
    signs = [make_record(), make_record(id="other_id")]
    with pytest.raises(DictionaryError, match="duplicate gloss"):
        SignDictionary.from_file(write_dictionary(tmp_path, signs))


def test_duplicate_id_is_rejected(tmp_path):
    signs = [make_record(), make_record(gloss="OTHER")]
    with pytest.raises(DictionaryError, match="duplicate sign id"):
        SignDictionary.from_file(write_dictionary(tmp_path, signs))


def test_missing_file_gives_clear_error(tmp_path):
    with pytest.raises(DictionaryError, match="not found"):
        SignDictionary.from_file(tmp_path / "missing.json")


def test_invalid_json_gives_clear_error(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(DictionaryError, match="not valid JSON"):
        SignDictionary.from_file(path)


def test_invalid_record_reports_its_position(tmp_path):
    signs = [make_record(), make_record(id="b", gloss="b")]
    with pytest.raises(DictionaryError, match="position 1"):
        SignDictionary.from_file(write_dictionary(tmp_path, signs))


# ---- The real data file ----

def test_real_dictionary_loads():
    sd = SignDictionary.from_file(SIGNS_FILE)
    assert len(sd) >= 5


def test_every_sign_maps_to_an_existing_animation_clip():
    """Every gloss maps to an animation present in the avatar file."""
    sd = SignDictionary.from_file(SIGNS_FILE)
    clips = list_glb_clips(AVATAR_FILE)

    for gloss in sd.glosses():
        record = sd.get_by_gloss(gloss)
        assert record.animation_clip in clips, (
            f"{gloss}: clip {record.animation_clip!r} not in avatar file"
        )


def test_recorded_durations_match_the_clips():
    sd = SignDictionary.from_file(SIGNS_FILE)
    clips = list_glb_clips(AVATAR_FILE)

    for gloss in sd.glosses():
        record = sd.get_by_gloss(gloss)
        assert abs(
            record.duration_ms - clips[record.animation_clip] * 1000
        ) <= 5, gloss


def test_placeholder_signs_are_not_marked_validated():
    sd = SignDictionary.from_file(SIGNS_FILE)
    assert len(sd.unvalidated()) == len(sd)
