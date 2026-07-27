# Scripts

Python automation for NAS workflows.

This repository contains three NAS commands:

- `organize-media`: mirror media into a library and keep English, German, and Chinese audio tracks plus English subtitles
- `organize-fotos`: sort temporary photos and videos into dated folders
- `organize-downloads`: sort temporary downloads into dated folders

## Table Of Contents

- [Quick Start](#quick-start)
- [Project Overview](#project-overview)
- [Jobs](#jobs)
- [Operational Behavior](#operational-behavior)
- [Configuration](#configuration)
- [Execution](#execution)
- [System Dependencies](#system-dependencies)
- [Quality Checks](#quality-checks)
- [Testing](#testing)
- [Known Limitations](#known-limitations)
- [Development Rules](#development-rules)
- [Troubleshooting](#troubleshooting)

## Quick Start

Install dependencies and run the test suite:

```bash
git clone https://github.com/SergejSchweizer/scripts.git /home/dev_scripts/scripts
cd /home/dev_scripts/scripts
. .venv/bin/activate
python -m pip install -e .[dev]
.venv/bin/pytest -q
```

Run the CLI:

```bash
python -m scripts
```

## Project Overview

The codebase is organized by responsibility:

| Path | Responsibility |
| --- | --- |
| `src/scripts/cli.py` | Top-level command parsing and dispatch |
| `src/scripts/__main__.py` | `python -m scripts` entrypoint |
| `src/scripts/config/` | Environment-driven runtime config |
| `src/scripts/jobs/` | Job orchestration and workflow logic |
| `src/scripts/utils/` | Shared helpers for extensions, file metadata, organizer paths, logging, locking, media commands, and state |
| `tests/unit/` | Fast unit tests grouped by config, jobs, utilities, and script behavior |

Architecture graph:

```text
+---------------------------+
| CLI Entrypoint            |
| (__main__.py)             |
+-------------+-------------+
              |
              v
+---------------------------+
| Jobs (workflow facade)    |
| jobs/organize_media   |
| jobs/organize_fotos  |
| jobs/organize_downloads |
+-------------+-------------+
              |
      +-------+--------+
      |                |
      v                v
+-------------+  +------------------+
| Config      |  | Utils            |
| config/*    |  | media, logging,  |
|             |  | locking, state   |
+-------------+  +------------------+
```

Each job follows the same general lifecycle:

1. Load config.
2. Set up a per-script logger.
3. Acquire a file lock.
4. Run the workflow.
5. Persist state if needed.
6. Release the lock.

## Jobs

### `organize-media`

Purpose: organize media from a source tree into a destination library, prune stale files, and keep only English audio and subtitle streams.

Behavior:

| Item | Details |
| --- | --- |
| Input | Media files in `SOURCE_DIR` |
| Output | Copied media in `DEST_DIR` |
| Copy strategy | Copies new files and refreshes destination files when source content changed |
| Cleanup | Removes stale files and empty directories |
| Stream filtering | Uses iterative `ffprobe`/`ffmpeg` passes to remove all non-English audio and subtitle streams |
| Cache | Stores verification state in a checksum-based JSON file |
| Safety | Uses a lock file to prevent overlapping runs |

Entry points:

```bash
python -m scripts organize-media
```

Flow graph:

```text
SOURCE_DIR ---> organize_media_files() -----------+
                                              |
                                              v
                                DEST_DIR (copied/updated files)
                                              |
                                              v
                           keep_only_english_audio_and_subtitles()
                                              |
                     +------------------------+----------------------+
                     |                                               |
                     v                                               v
         cache hit -> skip                                 non-English streams
                                                             -> ffmpeg pass(es)
                                                             -> verify w/ ffprobe
                                                             -> replace original
                                              |
                                              v
                                  save state JSON + cleanup temp files
```

Important detail:

- Already verified files are skipped on later runs unless the policy version changes or the file changes.
- Temporary files created by this script (`.scripts_tmp.*`) under `DEST_DIR` are removed during cleanup.

Stream filtering internals (`organize-media`):

1. The job loads the previous verification state from JSON.
2. For each destination media file, it checks whether the cached state is still valid by size and `mtime_ns`.
3. If the cache entry is valid, the file is skipped immediately (no `ffprobe`, no `ffmpeg`).
4. A `sha256` checksum is computed only when needed for cache reconciliation (not unconditionally).
5. If probing shows only allowed audio streams (`eng`/`en`, `de`/`deu`/`ger`, `zh`/`zho`/`chi`) and English subtitles, the file is marked verified and no remux is executed.
6. If non-English streams exist, the filter runs in iterative passes with a maximum of 20 passes per file.
7. In each pass, exactly one non-English stream is selected (the first matching stream index) and excluded from mapping.
8. `ffmpeg` remuxes with `-c copy` into `.scripts_tmp.<ext>` so streams are copied without re-encoding.
9. The temporary output is re-probed; only if verification succeeds is it atomically moved over the original file.
10. If non-English streams remain, the next pass starts; if none remain, processing for that file stops.
11. Any leftover `.scripts_tmp.*` files are removed at the end of the job.

Why this avoids unnecessary work:

- Verified files are skipped using cached metadata.
- Checksums are lazy (computed only for specific validation paths).
- Clean files never enter `ffmpeg`.
- `ffmpeg` uses stream copy (`-c copy`) instead of expensive transcoding.
- Processing stops as soon as the file is fully clean.

### `organize-fotos` and `organize-downloads`

Purpose: sort temporary photos, videos, and downloads into dated folders.

Behavior:

| Item | Details |
| --- | --- |
| Input | Matching files in `TEMP_DIR`; `organize-downloads` also moves top-level directories |
| Output | `organize-fotos`: `YYYY-MM/raw`, `YYYY-MM/img`, or `YYYY-MM/vid`; `organize-downloads`: `YYYY-MM` only |
| Default scan mode | Top-level files only for media; top-level files and non-month directories for downloads |
| Optional scan mode | `--reorganize-existing` scans nested existing folders too |
| Timestamps | Moved files and directories keep their original access and modified timestamps where the filesystem permits it |
| Safety | Uses a lock file to prevent overlapping runs |

Entry points:

```bash
python -m scripts organize-fotos
python -m scripts organize-fotos --reorganize-existing
python -m scripts organize-downloads
python -m scripts organize-downloads --reorganize-existing
```

Flow graph:

```text
TEMP_DIR --> collect matching items --> build destination bucket (YYYY-MM or YYYY-MM/raw|img|vid)
                                         |
                                         v
                            resolve conflicts (overwrite|skip|rename)
                                         |
                                         v
                                       move file
                                         |
                                         v
                            preserve timestamps + optional chown

Implementation note: organizer jobs build explicit move plans before mutating
the filesystem, so conflict policy, routing, timestamp restoration, and
ownership handling remain independently testable.
```

## Operational Behavior

Locking:

- Each job uses a dedicated lock file.
- If another instance is already running, the new run exits cleanly.

Logging:

- Each job writes to its own log file under the repository-local `.logs/` directory.
- Logs use a shared format with timestamp, level, script name, and process id.
- Rotated log files stay uncompressed for 3 weeks, are compressed with gzip after that, and are deleted after 3 months.
- The logger does not write job logs to NAS or temporary system directories.

State:

- `organize-media` stores checksum-based verification state in JSON.
- `organize-fotos` does not keep a persistent state file.

## Configuration

### Organize Media

Environment variables:

- `SOURCE_DIR`
- `DEST_DIR`
- `LOCK_FILE`
- `STATE_FILE`
- `MEDIA_EXTENSIONS`
- `FFMPEG_THREADS`

Defaults:

- `SOURCE_DIR`: `/volume1/Torrents`
- `DEST_DIR`: `/volume1/Media`
- `LOCK_FILE`: `/tmp/media.lock`
- `STATE_FILE`: `.logs/organize_media.state.json`

### Fotos And Downloads

Environment variables:

- `TEMP_DIR`
- `LOCK_FILE`
- `REORGANIZE_EXISTING`
- `FILE_EXTENSIONS`
- `RAW_EXTENSIONS`
- `VIDEO_EXTENSIONS`
- `OWNER_USER`
- `OWNER_GROUP`
- `CONFLICT_POLICY` (`overwrite`, `skip`, or `rename`)

Defaults:

- `TEMP_DIR`: `/volume1/Temp/Fotos` for `organize-fotos`, `/volume1/Temp/Downloads` for `organize-downloads`
- `LOCK_FILE`: `/tmp/organize_fotos.lock` for `organize-fotos`, `/tmp/organize_downloads.lock` for `organize-downloads`
- `CONFLICT_POLICY`: `overwrite`

Notes:

- `FILE_EXTENSIONS`, `RAW_EXTENSIONS`, and `VIDEO_EXTENSIONS` are matched case-insensitively.
- `organize-downloads` uses the same file extensions but does not split files into `img/`, `vid/`, or `raw/` subfolders.

## Execution

### Direct CLI

```bash
python -m scripts organize-media
python -m scripts organize-fotos
python -m scripts organize-downloads
```

### Cron Examples

The canonical schedule is versioned in `cron/scripts.crontab`. Install it for
the current user with:

```bash
cd /home/dev_scripts/scripts
crontab cron/scripts.crontab
```

The installed entries use the renamed repository and module paths:

```bash
55 23 * * * cd "/home/dev_scripts/scripts" && LOCK_FILE="/home/dev_scripts/scripts/.locks/organize-fotos.lock" "/home/dev_scripts/scripts/.venv/bin/python" -m scripts organize-fotos
15 21 * * * cd "/home/dev_scripts/scripts" && LOCK_FILE="/home/dev_scripts/scripts/.locks/organize-downloads.lock" "/home/dev_scripts/scripts/.venv/bin/python" -m scripts organize-downloads
0 * * * * cd "/home/dev_scripts/scripts" && LOCK_FILE="/home/dev_scripts/scripts/.locks/organize-media.lock" "/home/dev_scripts/scripts/.venv/bin/python" -m scripts organize-media
```

If the repository is installed elsewhere, update the `SCRIPTS_PROJECT`,
`SCRIPTS_PYTHON`, and lock-file variables in `cron/scripts.crontab` before
installing it.

## System Dependencies

Python dependencies live in `pyproject.toml`.

The `organize-media` job also needs:

- `ffmpeg`
- `ffprobe`

On Debian and Ubuntu systems:

```bash
sudo apt update
sudo apt install -y ffmpeg
```

## Quality Checks

Run Ruff (with fixes):

```bash
.venv/bin/ruff check --fix .
```

Run MyPy:

```bash
.venv/bin/mypy
```

Enable repository pre-commit hooks:

```bash
git config core.hooksPath .githooks
```

The pre-commit hook runs:

- `ruff check src tests`
- `mypy`
- `pytest -q`

## Testing

Run all tests with coverage enforcement (minimum 92%):

```bash
.venv/bin/pytest -q
```

Run only the unit suites:

```bash
.venv/bin/pytest -q tests/unit
```

Generate an explicit coverage report:

```bash
.venv/bin/pytest --cov=src/scripts --cov-report=term-missing
```

Run verbose coverage with test output and branch details:

```bash
.venv/bin/pytest -vv --cov=src/scripts --cov-branch --cov-report=term-missing
```

Generate an HTML coverage report:

```bash
.venv/bin/pytest --cov=src/scripts --cov-branch --cov-report=html
```

Then open `htmlcov/index.html` in your browser.

The repository currently includes unit coverage for:

- CLI dispatch
- config loading
- media copy and stream filtering
- temp-file organization and destination routing
- logger setup and file locking

Some `organize-media` tests depend on local fixture files under `tests/data/organize_media`.
If that directory is missing, those fixture-dependent tests are skipped automatically.

## Known Limitations

- Linux exposes `ctime` as metadata-change time, not portable creation time. The organizer preserves original access and modified timestamps, but true creation/birth time can only be retained when the underlying filesystem and runtime preserve it during the move.

## Development Rules

- Keep job-specific behavior in `src/scripts/jobs/`.
- Keep reusable logic in `src/scripts/utils/`.
- Keep jobs isolated from each other.
- Update or add tests when behavior changes.
- Keep log output expressive and consistent.
- Use Conventional Commits for commit messages and pull request titles, for example `fix(logging): compress old rotated logs`.

## Troubleshooting

If a job exits immediately:

- Check the lock file for a stale or active run.
- Verify the configured directories exist.
- Confirm the log directory is writable.

If `organize-media` fails:

- Confirm `ffmpeg` and `ffprobe` are installed and on `PATH`.
- Check the job log for verification or remuxing errors for the specific file.
