"""The session key must never be the public default (config.load_secret_key)."""
import os
import stat

import pytest

import config


@pytest.mark.parametrize("value", [None, "", "  ", "change-me-please"])
def test_public_default_is_replaced_by_a_random_key(tmp_path, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("TSM_SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("TSM_SECRET_KEY", value)
    key = config.load_secret_key(tmp_path)
    assert key != "change-me-please"
    assert len(key) == 64
    assert config.load_secret_key(tmp_path) == key, "key must survive a restart"


def test_two_installations_get_different_keys(tmp_path, monkeypatch):
    monkeypatch.delenv("TSM_SECRET_KEY", raising=False)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert config.load_secret_key(tmp_path / "a") != config.load_secret_key(tmp_path / "b")


def test_own_key_wins_and_writes_no_file(tmp_path, monkeypatch):
    monkeypatch.setenv("TSM_SECRET_KEY", "my-own-key")
    assert config.load_secret_key(tmp_path) == "my-own-key"
    assert not (tmp_path / "secret.key").exists()


def test_empty_key_file_stops_the_app(tmp_path, monkeypatch):
    monkeypatch.delenv("TSM_SECRET_KEY", raising=False)
    (tmp_path / "secret.key").write_text("")
    with pytest.raises(RuntimeError):
        config.load_secret_key(tmp_path)


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_key_file_is_private(tmp_path, monkeypatch):
    monkeypatch.delenv("TSM_SECRET_KEY", raising=False)
    config.load_secret_key(tmp_path)
    assert stat.S_IMODE((tmp_path / "secret.key").stat().st_mode) == 0o600
