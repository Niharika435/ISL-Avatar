from app.core.config import AVATAR_FILE, SIGNS_FILE
from app.signs.dictionary import SignDictionary
from app.signs.glb_clips import list_glb_clips
from app.signs.models import SignRecord
from app.signs.validate import find_problems, main


def test_real_dictionary_has_no_problems():
    dictionary = SignDictionary.from_file(SIGNS_FILE)
    assert find_problems(dictionary, list_glb_clips(AVATAR_FILE)) == []


def test_finds_missing_clip_and_wrong_duration():
    records = [
        SignRecord.model_validate(
            {
                "id": "a",
                "gloss": "A",
                "contexts": ["t"],
                "animation_clip": "Nope",
                "duration_ms": 1000,
            }
        ),
        SignRecord.model_validate(
            {
                "id": "b",
                "gloss": "B",
                "contexts": ["t"],
                "animation_clip": "Wave",
                "duration_ms": 5000,
            }
        ),
    ]
    problems = find_problems(SignDictionary(records), {"Wave": 1.833})
    assert len(problems) == 2
    assert "not in the avatar file" in problems[0]
    assert "duration_ms" in problems[1]


def test_release_gate_fails_while_signs_are_unvalidated():
    assert main([]) == 0
    assert main(["--release"]) == 1