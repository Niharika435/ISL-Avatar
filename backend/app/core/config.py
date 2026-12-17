
"""Settings and file locations. Paths are computed from this file's location, so they work from any folder."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # .../ISL-Avatar

SIGNS_FILE = PROJECT_ROOT / "data" / "sign_dictionary" / "signs.json"
AVATAR_FILE = PROJECT_ROOT / "avatar" / "test-avatar.glb"

# How long (ms) one sign blends into the next (PRD FR-024, basic transitions).
TRANSITION_MS = 250

# Browsers allowed to call the API directly.
ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

# Input limits.
MAX_GLOSSES = 50
MAX_GLOSS_LENGTH = 64
# Language data (PRD Section 26: data/ folder).
RULES_FILE = PROJECT_ROOT / "data" / "grammar_rules" / "rules.json"
SYNONYMS_FILE = PROJECT_ROOT / "data" / "phrases" / "synonyms.json"
SENTENCES_FILE = PROJECT_ROOT / "data" / "test_sentences" / "test_sentences.json"
MAX_TEXT_LENGTH = 300
# Phase 4: Audio transcription settings.
import os

WHISPER_MODEL = os.environ.get(
    "ISL_WHISPER_MODEL", "base.en"
).strip() or "base.en"

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_AUDIO_SECONDS = 30
MIN_AUDIO_SECONDS = 0.3

LOW_CONFIDENCE_BELOW = 0.6

ALLOWED_AUDIO_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/aac",
    "audio/flac",
}

TRANSCRIBE_LIMIT = (10, 60)
TEXT_LIMIT = (120, 60)