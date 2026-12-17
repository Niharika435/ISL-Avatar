"""Entry point. Start the server from the ``backend`` folder with:

    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

import logging

from app.api.factory import create_app
from app.asr.service import ASRService
from app.core.config import AVATAR_FILE, SIGNS_FILE
from app.core.loaders import build_default_translator
from app.signs.dictionary import SignDictionary
from app.signs.glb_clips import list_glb_clips

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")

_dictionary = SignDictionary.from_file(SIGNS_FILE)
_clips = set(list_glb_clips(AVATAR_FILE))
_translator = build_default_translator(_dictionary)
_asr_service = ASRService()
app = create_app(_dictionary, _clips, _translator, _asr_service)

_asr_service.start_loading()