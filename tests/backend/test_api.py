import pytest
from fastapi.testclient import TestClient

from app.api.factory import create_app
from app.core.config import AVATAR_FILE, MAX_GLOSSES, SIGNS_FILE
from app.signs.dictionary import SignDictionary
from app.signs.glb_clips import list_glb_clips


@pytest.fixture(scope="module")
def client() -> TestClient:
    dictionary = SignDictionary.from_file(SIGNS_FILE)
    return TestClient(create_app(dictionary, set(list_glb_clips(AVATAR_FILE))))


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["sign_count"] >= 10


def test_list_signs_returns_every_record(client):
    signs = client.get("/signs").json()
    assert len(signs) == client.get("/health").json()["sign_count"]
    assert all(s["validated"] is False for s in signs)


def test_get_one_sign_and_404(client):
    assert client.get("/signs/test_wave").json()["gloss"] == "TEST_WAVE"
    assert client.get("/signs/does_not_exist").status_code == 404


def test_sequence_plays_in_order(client):
    r = client.post(
        "/sequence",
        json={"glosses": ["TEST_WAVE", "TEST_YES", "TEST_NO"]},
    )
    assert r.status_code == 200
    plan = r.json()
    assert [i["gloss"] for i in plan["items"]] == [
        "TEST_WAVE", "TEST_YES", "TEST_NO"
    ]
    starts = [i["start_ms"] for i in plan["items"]]
    assert starts == sorted(starts) and starts[0] == 0
    assert plan["all_validated"] is False
    assert plan["missing_count"] == 0


def test_sequence_reports_unknown_signs(client):
    plan = client.post(
        "/sequence",
        json={"glosses": ["TEST_WAVE", "TEST_FLY"]},
    ).json()
    assert plan["missing_count"] == 1
    assert plan["items"][1]["status"] == "missing"
    assert plan["items"][1]["reason"] == "no_sign"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"glosses": []},
        {"glosses": [""]},
        {"glosses": ["   "]},
        {"glosses": [123]},
        {"glosses": "TEST_WAVE"},
        {"glosses": ["X" * 65]},
        {"glosses": ["A"] * (MAX_GLOSSES + 1)},
    ],
)
def test_sequence_rejects_invalid_input(client, body):
    assert client.post("/sequence", json=body).status_code == 422


def test_cors_allows_only_the_app_origin(client):
    ok = client.get(
        "/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"

    other = client.get(
        "/health",
        headers={"Origin": "http://evil.example"},
    )
    assert "access-control-allow-origin" not in other.headers