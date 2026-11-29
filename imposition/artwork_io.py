"""Bounded JSON and atomic derivative-directory writes for artwork handoffs."""

import json
import os
import shutil
import tempfile
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def read_json(path):
    return parse_json_bytes(read_json_bytes(path))


def read_json_bytes(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("JSON input missing or exceeds size limit")

    return path.read_bytes()


def parse_json_bytes(data):
    if len(data) > MAX_BYTES:
        raise ValueError("JSON input exceeds size limit")

    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result

    return json.loads(
        data,
        object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")),
    )


def check_destination(destination, protected=()):
    raw = Path(destination).absolute()
    if any(
        p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in (raw, *raw.parents)
    ):
        raise ValueError("output path cannot traverse symlinks/junctions")
    dest = raw.resolve()
    if dest == dest.parent:
        raise ValueError("output cannot be a filesystem root")
    for original in protected:
        p = Path(original).resolve()
        if p == dest or p.is_relative_to(dest) or (p.is_dir() and dest.is_relative_to(p)):
            raise ValueError("output must not overlap original inputs")
    return dest


def _remove_owned(path, parent):
    path = Path(path)
    if (
        path.resolve().parent != parent.resolve()
        or not path.name.startswith(".artwork-")
        or path.is_symlink()
    ):
        raise ValueError("refusing cleanup outside owned staging directory")
    if path.exists():
        shutil.rmtree(path)


def _rename_no_replace(source, destination):
    if os.name == "nt":
        source.rename(destination)  # Windows rename never replaces an existing target.
        return
    import ctypes
    import errno
    import sys

    if sys.platform != "linux":
        raise OSError("atomic no-replace publication requires Windows or Linux")
    library = ctypes.CDLL(None, use_errno=True)
    rename = library.renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(source), -100, os.fsencode(destination), 1):
        code = ctypes.get_errno()
        if code == errno.EEXIST:
            raise FileExistsError(code, os.strerror(code), str(destination))
        raise OSError(code, os.strerror(code), str(destination))


def _check_existing(dest, overwrite):
    if dest.exists() and (not overwrite or not dest.is_dir()):
        raise ValueError("output exists; explicit overwrite required")
    if dest.exists() and not any(
        (dest / name).is_file()
        for name in (
            "layout-handoff.json",
            "design.json",
            "validation.json",
            "jcard-export.json",
            "jcard-jobs.json",
            "packing.json",
        )
    ):
        raise ValueError("overwrite requires a recognized artwork export directory")


def atomic_directory(destination, build, *, overwrite=False, protected=(), validate_published=None):
    dest = check_destination(destination, protected)
    _check_existing(dest, overwrite)
    dest.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".artwork-stage-", dir=dest.parent))
    backup = None
    committed = False
    published = False
    try:
        build(stage)
        check_destination(dest, protected)
        _check_existing(dest, overwrite)
        if dest.exists():
            backup = Path(tempfile.mkdtemp(prefix=".artwork-backup-", dir=dest.parent))
            backup.rmdir()
            if backup.resolve().parent != dest.parent or dest.resolve().parent != dest.parent:
                raise ValueError("unsafe rename target")
            os.replace(dest, backup)
        try:
            if overwrite:
                os.replace(stage, dest)
            else:
                _rename_no_replace(stage, dest)
            published = True
            if validate_published is not None:
                validate_published(dest)
            committed = True
        except BaseException:
            if published:
                try:
                    os.replace(dest, stage)
                except OSError as cleanup_error:
                    raise OSError(
                        f"Failed to reclaim output; originals preserved at {backup or dest}"
                    ) from cleanup_error
            if backup is not None:
                try:
                    os.replace(backup, dest)
                except OSError as rollback_error:
                    raise OSError(
                        f"Output restore failed; original artifacts preserved at {backup}"
                    ) from rollback_error
                backup = None
            raise
    finally:
        _remove_owned(stage, dest.parent)
        if backup is not None and committed:
            _remove_owned(backup, dest.parent)
    return dest
