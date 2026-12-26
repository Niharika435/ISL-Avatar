from fastapi.testclient import TestClient

from app.api.factory import create_app
from app.signs import landmark_service
from app.signs.dictionary import SignDictionary


def client() -> TestClient:
    # The landmark routes use neither the translator nor speech recognition.
    return TestClient(create_app(SignDictionary([]), set(), None, None))


def test_catalog_lists_each_sign_once(tmp_path, monkeypatch):
    for name in ("Water__a.npy", "Water__b.npy", "Hello__a.npy", "notes.txt"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr(landmark_service, "POSE_ROOT", tmp_path)

    assert client().get("/landmarks").json() == {"signs": ["Hello", "Water"]}


def test_missing_sign_is_404(tmp_path, monkeypatch):
    monkeypatch.setattr(landmark_service, "POSE_ROOT", tmp_path)

    assert client().get("/landmarks/Book").status_code == 404
