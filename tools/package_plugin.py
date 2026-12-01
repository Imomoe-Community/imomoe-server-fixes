#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Package a built ServerFixes plugin and the licenses from its SDK checkout."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

PLUGIN = "game/csgo/addons/plugify/envs/imomoe_server_fixes"
BINARIES = {
    "windows-x64": ("imomoe-server-fixes.dll", b"MZ"),
    "linux-x64": ("libimomoe-server-fixes.so", b"\x7fELF"),
}
LICENSE_NAMES = {"LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING", "COPYING.txt"}


def sdk_licenses(source: Path):
    for directory, subdirs, names in os.walk(source):
        subdirs[:] = [name for name in subdirs if name not in (".git", "build")]
        for name in LICENSE_NAMES.intersection(names):
            path = Path(directory) / name
            if path.is_file():
                yield path


def package_plugin(repo: Path, platform: str, bin_dir: Path, sdk_source: Path, archive: Path,
                   *, stage: Path | None = None, replace: bool = False) -> None:
    name, magic = BINARIES[platform]
    binary = bin_dir / name
    with binary.open("rb") as stream:
        if stream.read(len(magic)) != magic:
            raise ValueError(f"Binary does not match {platform}: {binary}")

    licenses = {f"{PLUGIN}/THIRD_PARTY/{p.relative_to(sdk_source).as_posix()}": p
                for p in sdk_licenses(sdk_source)}
    if not licenses:
        raise FileNotFoundError(f"Pinned SDK source contains no license files: {sdk_source}")
    files = {f"{PLUGIN}/{rel}": repo / rel
             for rel in ("imomoe_server_fixes.pplugin", "gamedata/imomoe_server_fixes.jsonc", "LICENSE")}
    files[f"{PLUGIN}/bin/{name}"] = binary
    files.update(licenses)
    if stage is not None:
        for member, source in files.items():
            destination = stage / member
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            files[member] = destination

    archive.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, "w" if replace else "x", compression=ZIP_DEFLATED) as zf:
        for member, source in sorted(files.items()):
            zf.write(source, member)
    with ZipFile(archive) as zf:
        if set(zf.namelist()) != files.keys() or zf.testzip() is not None:
            raise ValueError(f"Archive validation failed: {archive}")
    print(f"Verified {platform} package: {archive}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=BINARIES)
    parser.add_argument("bin_dir", type=Path)
    parser.add_argument("sdk_source", type=Path)
    parser.add_argument("archive", type=Path, help="release ZIP to write or replace")
    args = parser.parse_args()
    package_plugin(Path(__file__).resolve().parents[1], args.platform, args.bin_dir,
                   args.sdk_source, args.archive, replace=True)
