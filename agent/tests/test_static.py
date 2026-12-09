import pytest
from fastapi.testclient import TestClient

from app import main

pytestmark = pytest.mark.skipif(main.DIST is None, reason="web/dist not built")
client = TestClient(main.app)


@pytest.mark.parametrize("path", ["/", "/app", "/app/some/deep/link"])
def test_spa_shell(path):
    r = client.get(path)
    assert r.status_code == 200 and "<div id=\"root\">" in r.text


def test_unknown_api_path_is_404_not_shell():
    assert client.get("/api/nope").status_code == 404


def test_health_and_traversal():
    assert client.get("/health").json() == {"status": "ok"}
    r = client.get("/..%2fapp%2fmain.py")
    assert "FastAPI" not in r.text
