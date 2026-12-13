import pytest

from app.sequencer.sequencer import build_sequence
from app.signs.dictionary import SignDictionary
from app.signs.models import SignRecord


def sign(gloss: str, clip: str, duration_ms: int, **extra) -> SignRecord:
    return SignRecord.model_validate(
        {
            "id": gloss.lower(),
            "gloss": gloss,
            "contexts": ["test"],
            "animation_clip": clip,
            "duration_ms": duration_ms,
            **extra,
        }
    )


@pytest.fixture
def dictionary() -> SignDictionary:
    return SignDictionary(
        [
            sign("A", "ClipA", 2000),
            sign("B", "ClipB", 1000),
            sign("C", "ClipC", 400),
            sign("V", "ClipV", 1000, validated=True, validated_by="Test Expert"),
        ]
    )


def test_items_keep_the_input_order(dictionary):
    plan = build_sequence(["B", "A", "C"], dictionary, transition_ms=0)
    assert [i.gloss for i in plan.items] == ["B", "A", "C"]
    assert [i.position for i in plan.items] == [0, 1, 2]


def test_without_transition_clips_play_back_to_back(dictionary):
    plan = build_sequence(["A", "B"], dictionary, transition_ms=0)
    assert [i.start_ms for i in plan.items] == [0, 2000]
    assert plan.total_duration_ms == 3000


def test_transition_overlaps_consecutive_clips(dictionary):
    plan = build_sequence(["A", "B"], dictionary, transition_ms=250)
    assert [i.start_ms for i in plan.items] == [0, 1750]
    assert plan.total_duration_ms == 2750


def test_overlap_never_exceeds_half_of_a_short_clip(dictionary):
    plan = build_sequence(["A", "C"], dictionary, transition_ms=1000)
    assert plan.items[1].start_ms == 2000 - 200


def test_lookup_ignores_case_and_spaces(dictionary):
    plan = build_sequence([" a "], dictionary)
    assert plan.items[0].status == "ok"
    assert plan.items[0].gloss == "A"


def test_unknown_gloss_becomes_a_visible_marker_not_a_substitute(dictionary):
    plan = build_sequence(["A", "FLY", "B"], dictionary, transition_ms=0)
    marker = plan.items[1]
    assert marker.status == "missing"
    assert marker.reason == "no_sign"
    assert marker.gloss == "FLY"
    assert marker.start_ms is None and marker.duration_ms == 0 and marker.animation_clip is None
    assert plan.missing_count == 1
    assert [i.start_ms for i in (plan.items[0], plan.items[2])] == [0, 2000]


def test_sign_with_missing_animation_is_detected(dictionary):
    plan = build_sequence(
        ["A", "B"], dictionary, available_clips={"ClipA"}, transition_ms=0
    )
    assert plan.items[0].status == "ok"
    assert plan.items[1].status == "missing"
    assert plan.items[1].reason == "no_animation"
    assert plan.items[1].sign_id == "b"


def test_duplicates_are_allowed(dictionary):
    plan = build_sequence(["A", "A"], dictionary, transition_ms=0)
    assert [i.start_ms for i in plan.items] == [0, 2000]


def test_all_missing_gives_zero_duration(dictionary):
    plan = build_sequence(["X", "Y"], dictionary)
    assert plan.total_duration_ms == 0
    assert plan.missing_count == 2
    assert plan.all_validated is False


def test_empty_list_is_safe(dictionary):
    plan = build_sequence([], dictionary)
    assert plan.items == []
    assert plan.total_duration_ms == 0
    assert plan.all_validated is False


def test_all_validated_only_when_every_item_is_a_validated_sign(dictionary):
    assert build_sequence(["V", "V"], dictionary).all_validated is True
    assert build_sequence(["V", "A"], dictionary).all_validated is False
    assert build_sequence(["V", "NOPE"], dictionary).all_validated is False


def test_start_times_strictly_increase_and_never_triple_overlap(dictionary):
    plan = build_sequence(
        ["A", "C", "C", "C", "B"], dictionary, transition_ms=250
    )
    ok = [i for i in plan.items if i.status == "ok"]
    starts = [i.start_ms for i in ok]
    assert starts == sorted(set(starts))
    for k in range(len(ok) - 2):
        assert ok[k].start_ms + ok[k].duration_ms <= ok[k + 2].start_ms