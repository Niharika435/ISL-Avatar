"""Builds a timed playlist from a gloss list."""

from collections.abc import Collection, Sequence

from app.signs.dictionary import SignDictionary

from .models import PlaylistItem, SequencePlan


def build_sequence(
    glosses: Sequence[str],
    dictionary: SignDictionary,
    available_clips: Collection[str] | None = None,
    transition_ms: int = 250,
) -> SequencePlan:
    """Turns glosses into a plan, keeping the input order."""

    items: list[PlaylistItem] = []
    prev_start: int | None = None
    prev_duration = 0
    total = 0

    for position, raw in enumerate(glosses):
        gloss = raw.strip().upper()
        record = dictionary.get_by_gloss(gloss)

        if record is None:
            items.append(
                PlaylistItem(
                    position=position,
                    gloss=gloss,
                    status="missing",
                    reason="no_sign",
                )
            )
            continue

        if available_clips is not None and record.animation_clip not in available_clips:
            items.append(
                PlaylistItem(
                    position=position,
                    gloss=gloss,
                    status="missing",
                    reason="no_animation",
                    sign_id=record.id,
                    animation_clip=record.animation_clip,
                )
            )
            continue

        if prev_start is None:
            start = 0
        else:
            overlap = min(
                transition_ms,
                prev_duration // 2,
                record.duration_ms // 2,
            )
            start = prev_start + prev_duration - overlap

        items.append(
            PlaylistItem(
                position=position,
                gloss=gloss,
                status="ok",
                sign_id=record.id,
                animation_clip=record.animation_clip,
                start_ms=start,
                duration_ms=record.duration_ms,
                validated=record.validated,
            )
        )

        prev_start, prev_duration = start, record.duration_ms
        total = max(total, start + record.duration_ms)

    return SequencePlan(
        items=items,
        total_duration_ms=total,
        transition_ms=transition_ms,
        missing_count=sum(1 for item in items if item.status == "missing"),
        all_validated=bool(items)
        and all(item.status == "ok" and item.validated for item in items),
    )