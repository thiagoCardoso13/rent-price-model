import pytest

from rentmodel import ingest


class FakeResponse:
    def __init__(self, content: bytes):
        self.content = content

    def raise_for_status(self):
        pass


def test_download_caches(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        ingest.requests, "get", lambda url, timeout: calls.append(url) or FakeResponse(b"x")
    )
    path = tmp_path / "raw" / "a.csv"
    ingest.download("http://u", path)
    ingest.download("http://u", path)
    assert len(calls) == 1 and path.read_bytes() == b"x"
    ingest.download("http://u", path, force=True)
    assert len(calls) == 2
    assert not list(path.parent.glob("*.part"))


def test_empty_response_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest.requests, "get", lambda url, timeout: FakeResponse(b""))
    with pytest.raises(RuntimeError):
        ingest.download("http://u", tmp_path / "a.csv")
    assert not (tmp_path / "a.csv").exists()
