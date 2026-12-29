import json

import pytest

from app.services.model_settings import get_model_settings, save_model_settings


def test_model_settings_save_runtime_config_without_a_secret(monkeypatch, tmp_path):
    config_path = tmp_path / "model_settings.json"
    monkeypatch.setenv("MODEL_SETTINGS_FILE", str(config_path))

    saved = save_model_settings("https://provider.example/v1/", "research-model")

    assert saved["base_url"] == "https://provider.example/v1"
    assert saved["model"] == "research-model"
    assert "api_key" not in json.loads(config_path.read_text(encoding="utf-8"))
    assert get_model_settings()["model"] == "research-model"


@pytest.mark.parametrize("url", ["", "file:///tmp/model", "https://user:secret@example.com/v1"])
def test_model_settings_reject_unsafe_or_invalid_urls(url, monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_SETTINGS_FILE", str(tmp_path / "settings.json"))
    with pytest.raises(ValueError):
        save_model_settings(url, "model")
