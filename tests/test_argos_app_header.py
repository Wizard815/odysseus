"""Argos (the homelab model hub) is told the app's name; cloud providers are not."""
from src.endpoint_resolver import build_headers


def test_self_hosted_server_hears_odysseus():
    assert build_headers("k", "http://127.0.0.1:8080/v1")["X-Argos-App"] == "Odysseus"


def test_cloud_provider_does_not():
    assert "X-Argos-App" not in build_headers("k", "https://api.openai.com/v1")
    assert "X-Argos-App" not in build_headers("k", "https://openrouter.ai/api/v1")
