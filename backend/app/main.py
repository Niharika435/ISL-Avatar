"""Entry point. Start the server from the backend folder with:

    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from app.api.factory import create_app
from app.core.config import AVATAR_FILE, SIGNS_FILE
from app.signs.dictionary import SignDictionary
from app.signs.glb_clips import list_glb_clips

# Load the dictionary once at startup.
# If the dictionary is invalid, the server refuses to start.
_dictionary = SignDictionary.from_file(SIGNS_FILE)
_clips = set(list_glb_clips(AVATAR_FILE))

app = create_app(_dictionary, _clips)