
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
