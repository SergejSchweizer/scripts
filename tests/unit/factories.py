"""Shared unit-test factories."""

from __future__ import annotations

from pathlib import Path

from scripts.config.organize_fotos import OrganizeFotosConfig
from scripts.config.organize_media import OrganizeMediaConfig


def make_organize_config(tmp_path: Path) -> OrganizeFotosConfig:
    """Build a deterministic organizer config for unit tests."""
    return OrganizeFotosConfig(
        script_name="organize_fotos",
        temp_dir=tmp_path / "temp",
        lock_file=tmp_path / "organize_fotos.lock",
        log_dir=tmp_path / ".logs",
        reorganize_existing=False,
        file_extensions=("jpg", "JPG", "arw", "ARW", "mp4", "MP4"),
        raw_extensions=("arw", "ARW"),
        video_extensions=("mp4", "MP4"),
        owner_user=None,
        owner_group=None,
        conflict_policy="overwrite",
    )


def make_organize_media_config(tmp_path: Path) -> OrganizeMediaConfig:
    """Build a deterministic organize-media config for unit tests."""
    return OrganizeMediaConfig(
        script_name="organize_media",
        source_dir=tmp_path / "source",
        dest_dir=tmp_path / "dest",
        lock_file=tmp_path / "media.lock",
        log_dir=tmp_path / ".logs",
        state_file=tmp_path / ".logs" / "organize_media.state.json",
        extensions=("mpg", "avi", "mp4", "mkv"),
        ffmpeg_threads=1,
    )
