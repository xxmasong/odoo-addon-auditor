"""Unpack an uploaded addon zip without trusting it.

Used by the CLI when it is given a ``.zip`` and by the browser playground for
uploads. Only the file types the rules read are extracted, every path must stay
inside the destination, and size and count limits stop a zip bomb.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path, PurePosixPath

KEEP_SUFFIXES = {".py", ".xml", ".csv"}
MAX_FILES = 2000
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 40 * 1024 * 1024


class ArchiveError(ValueError):
    """The archive is unreadable, unsafe or too large."""


def _safe_name(name: str) -> PurePosixPath | None:
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        return None
    if path.parts[0] == "__MACOSX" or any(p.startswith("._") for p in path.parts):
        return None
    return path


def read_zip(data: bytes) -> dict[str, str]:
    """Return {relative path: text} for the auditable files in a zip."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ArchiveError("this is not a zip file") from exc

    files: dict[str, str] = {}
    total = 0
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            path = _safe_name(info.filename)
            if path is None:
                if ".." in info.filename or info.filename.startswith("/"):
                    raise ArchiveError(f"unsafe path in zip: {info.filename}")
                continue
            if path.suffix not in KEEP_SUFFIXES:
                continue
            if info.file_size > MAX_FILE_BYTES:
                raise ArchiveError(f"{path} is larger than {MAX_FILE_BYTES // 1024} KB")
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                raise ArchiveError("the zip unpacks to more than 40 MB of source")
            if len(files) >= MAX_FILES:
                raise ArchiveError(f"the zip holds more than {MAX_FILES} source files")
            raw = archive.read(info)
            if len(raw) > MAX_FILE_BYTES:
                raise ArchiveError(f"{path} is larger than declared")
            files[path.as_posix()] = raw.decode("utf-8", errors="replace")
    return files


def write_tree(files: dict[str, str], dest: Path) -> Path:
    """Write a {path: text} map under ``dest``, refusing paths that escape it."""
    dest = dest.resolve()
    for name, text in files.items():
        safe = _safe_name(name)
        if safe is None:
            raise ArchiveError(f"unsafe path: {name}")
        target = (dest / safe).resolve()
        if dest not in target.parents:
            raise ArchiveError(f"unsafe path: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return dest


def extract(zip_path: Path, dest: Path) -> Path:
    return write_tree(read_zip(zip_path.read_bytes()), dest)
