# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Offer only reviewed source files. Never copy a checkout or runtime directory."""

import argparse
import io
import stat
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent


def files(root=ROOT):
    manifest = root / "SOURCE_FILES"
    if manifest.is_symlink():
        raise ValueError("Invalid source manifest")
    names = manifest.read_text().splitlines()
    if not names or names != sorted(set(names)) or "SOURCE_FILES" not in names:
        raise ValueError("Invalid source manifest")
    for name in names:
        path = root / name
        if (
            not name
            or Path(name).is_absolute()
            or ".." in Path(name).parts
            or path.resolve() != path
        ):
            raise ValueError("Unsafe source path")
        if not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError("Missing or oversized source: " + name)
        yield name, path


def archive(root=ROOT):
    data = io.BytesIO()
    with ZipFile(data, "w") as out:
        for name, path in files(root):
            info = ZipInfo("Pullticker/" + name)
            mode = 0o755 if path.stat().st_mode & stat.S_IXUSR else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            out.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    return data.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = archive()
    if not args.check:
        Path("release").mkdir(exist_ok=True)
        Path("release/Pullticker.zip").write_bytes(payload)
    with ZipFile(io.BytesIO(payload)) as bundle:
        assert bundle.testzip() is None
        print(len(bundle.namelist()), "source files,", len(payload), "bytes")
