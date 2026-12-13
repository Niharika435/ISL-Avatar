"""Checks the sign dictionary against the avatar file."""

import argparse
import sys

from app.core.config import AVATAR_FILE, SIGNS_FILE

from .dictionary import DictionaryError, SignDictionary
from .glb_clips import list_glb_clips


def find_problems(
    dictionary: SignDictionary,
    clips: dict[str, float],
    tolerance_ms: int = 5,
) -> list[str]:
    problems: list[str] = []

    for gloss in dictionary.glosses():
        record = dictionary.get_by_gloss(gloss)
        if record is None:
            continue

        if record.animation_clip not in clips:
            problems.append(
                f"{gloss}: animation clip {record.animation_clip!r} "
                "is not in the avatar file"
            )
            continue

        actual_ms = clips[record.animation_clip] * 1000
        if abs(record.duration_ms - actual_ms) > tolerance_ms:
            problems.append(
                f"{gloss}: duration_ms is {record.duration_ms} "
                f"but the clip is {actual_ms:.0f} ms long"
            )

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the sign dictionary.")
    parser.add_argument(
        "--release",
        action="store_true",
        help="fail if any sign is not expert-validated",
    )
    args = parser.parse_args(argv)

    try:
        dictionary = SignDictionary.from_file(SIGNS_FILE)
    except DictionaryError as exc:
        print(f"ERROR: {exc}")
        return 1

    problems = find_problems(dictionary, list_glb_clips(AVATAR_FILE))
    unvalidated = dictionary.unvalidated()

    print(
        f"Signs: {len(dictionary)} | "
        f"validated: {len(dictionary) - len(unvalidated)} | "
        f"not validated: {len(unvalidated)}"
    )

    for line in problems:
        print(f"PROBLEM: {line}")

    if unvalidated:
        print(
            "Not validated (an ISL expert must approve these before release): "
            + ", ".join(r.gloss for r in unvalidated)
        )

    if problems:
        return 1

    if args.release and unvalidated:
        print("RELEASE GATE FAILED: unvalidated signs present.")
        return 1

    print("OK: no structural problems.")
    return 0


if __name__ == "__main__":
    sys.exit(main())