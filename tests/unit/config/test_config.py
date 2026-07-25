from __future__ import annotations

import pytest

from scripts.config.organize_fotos import (
    _parse_bool_env,
    _parse_conflict_policy,
    _parse_csv_env,
    load_organize_downloads_config,
    load_organize_fotos_config,
)
from scripts.config.organize_media import load_organize_media_config


def test_parse_helpers_cover_invalid_and_empty_inputs() -> None:
    assert _parse_csv_env("", ("jpg",)) == ("jpg",)
    assert _parse_csv_env(" , ", ("jpg",)) == ("jpg",)
    assert _parse_csv_env(" JPG,ARW ", ("jpg",)) == ("jpg", "arw")
    assert _parse_bool_env("maybe", default=True) is True
    assert _parse_bool_env("off", default=True) is False
    assert _parse_conflict_policy("rename") == "rename"
    assert _parse_conflict_policy("invalid") == "overwrite"


def test_load_organize_media_config_parses_extensions_and_threads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MEDIA_EXTENSIONS", " MKV, mp4 ")
    monkeypatch.setenv("FFMPEG_THREADS", "3")
    monkeypatch.setenv("CACHE_VALIDATION_MODE", "stat_only")
    cfg = load_organize_media_config()
    assert cfg.extensions == ("mkv", "mp4")
    assert cfg.ffmpeg_threads == 3
    assert cfg.cache_validation_mode == "stat_only"


def test_runtime_configs_ignore_external_log_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_DIR", "/tmp/external-logs")
    assert load_organize_media_config().log_dir.as_posix() == ".logs"
    assert load_organize_media_config().state_file.as_posix() == ".logs/organize_media.state.json"
    assert load_organize_fotos_config().log_dir.as_posix() == ".logs"
    assert load_organize_downloads_config().log_dir.as_posix() == ".logs"


def test_runtime_configs_use_dedicated_local_log_files() -> None:
    assert load_organize_media_config().log_file.as_posix() == ".logs/organize_media.log"
    assert load_organize_fotos_config().log_file.as_posix() == ".logs/organize_fotos.log"
    assert load_organize_downloads_config().log_file.as_posix() == ".logs/organize_downloads.log"
