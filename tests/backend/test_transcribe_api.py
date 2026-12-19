
import pytest
from fastapi.testclient import TestClient

from app.api.factory import create_app
from app.asr.whisper_engine import TranscriptionResult
from app.core.config import AVATAR_FILE, SIGNS_FILE
from app.core.loaders import build_default_translator
from app.signs.dictionary import SignDictionary
from app.signs.glb_clips import list_glb_clips


class FakeASRService:
    def __init__(self, ready=True):
        self.ready = ready
        self.loading = False
        self.error = None
        self.transcribe_calls = []

    def transcribe(self, audio_bytes):
        self.transcribe_calls.append(audio_bytes)

        return TranscriptionResult(
            text="hello how are you",
            language="en",
            confidence=0.95,
            low_confidence=False,
        )


@pytest.fixture
def api_client():
    dictionary = SignDictionary.from_file(SIGNS_FILE)
    translator = build_default_translator(dictionary)
    asr_service = FakeASRService()

    app = create_app(
        dictionary,
        set(list_glb_clips(AVATAR_FILE)),
        translator,
        asr_service,
    )

    return TestClient(app), asr_service


def test_transcribe_returns_recognized_text(api_client):
    client, service = api_client

    response = client.post(
        "/transcribe",
        content=b"fake audio data",
        headers={"Content-Type": "audio/wav"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "text": "hello how are you",
        "language": "en",
        "confidence": 0.95,
        "low_confidence": False,
    }

    assert service.transcribe_calls == [b"fake audio data"]


def test_transcribe_rejects_unsupported_audio_format(api_client):
    client, service = api_client

    response = client.post(
        "/transcribe",
        content=b"fake audio data",
        headers={"Content-Type": "text/plain"},
    )

    assert response.status_code == 415
    assert service.transcribe_calls == []


def test_transcribe_rejects_audio_when_model_not_ready():
    dictionary = SignDictionary.from_file(SIGNS_FILE)
    translator = build_default_translator(dictionary)
    service = FakeASRService(ready=False)

    app = create_app(
        dictionary,
        set(list_glb_clips(AVATAR_FILE)),
        translator,
        service,
    )

    client = TestClient(app)

    response = client.post(
        "/transcribe",
        content=b"fake audio data",
        headers={"Content-Type": "audio/wav"},
    )

    assert response.status_code == 503


def test_health_reports_asr_status(api_client):
    client, service = api_client

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["asr_ready"] is True
    assert response.json()["asr_loading"] is False
    assert response.json()["asr_error"] is None
def test_transcribe_rate_limit_blocks_excess_requests(api_client):
    client, service = api_client

    for _ in range(10):
        response = client.post(
            "/transcribe",
            content=b"fake audio data",
            headers={"Content-Type": "audio/wav"},
        )
        assert response.status_code == 200

    response = client.post(
        "/transcribe",
        content=b"fake audio data",
        headers={"Content-Type": "audio/wav"},
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert len(service.transcribe_calls) == 10