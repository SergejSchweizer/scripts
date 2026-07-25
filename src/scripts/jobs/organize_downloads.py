"""Organize temporary downloads into dated media folders."""

from __future__ import annotations

from scripts.config.organize_fotos import load_organize_downloads_config
from scripts.jobs.organize_fotos import run_organizer


def main(*, reorganize_existing: bool | None = None) -> int:
    """Run the temporary downloads organizer workflow."""
    return run_organizer(
        load_organize_downloads_config,
        reorganize_existing=reorganize_existing,
    )
