import sys
from types import SimpleNamespace

from app.core import config


def test_qdrant_client_uses_url_when_configured(monkeypatch):
    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setattr(config, "QDRANT_URL", "http://qdrant:6333")
    monkeypatch.setitem(sys.modules, "qdrant_client", SimpleNamespace(QdrantClient=FakeClient))

    client = config.get_qdrant_client()

    assert client.kwargs == {"url": "http://qdrant:6333"}
