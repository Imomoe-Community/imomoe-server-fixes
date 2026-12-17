#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Package a built ServerFixes plugin and the licenses from its SDK checkout."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import struct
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


def _parse_pe64_sections(pe: bytes):
    if len(pe) < 64 or pe[:2] != b"MZ":
        return None
    pe_offset, = struct.unpack_from("<I", pe, 0x3C)
    if pe_offset + 24 > len(pe) or pe[pe_offset:pe_offset + 4] != b"PE\0\0":
        return None
    section_count, = struct.unpack_from("<H", pe, pe_offset + 6)
    optional_size, = struct.unpack_from("<H", pe, pe_offset + 20)
    if optional_size < 128 or pe_offset + 24 + optional_size > len(pe):
        return None
    magic, = struct.unpack_from("<H", pe, pe_offset + 24)
    if magic != 0x20B:
        return None
    section_offset = pe_offset + 24 + optional_size
    if section_offset + 40 * section_count > len(pe):
        return None
    sections = []
    for index in range(section_count):
        offset = section_offset + 40 * index
        virtual_size, virtual_addr, raw_size, raw_addr = struct.unpack_from("<IIII", pe, offset + 8)
        flags, = struct.unpack_from("<I", pe, offset + 36)
        sections.append((virtual_addr, max(virtual_size, raw_size), raw_addr, flags))
    return pe_offset, sections


def _rva_to_offset(sections, rva: int) -> int:
    for virtual_addr, size, raw_addr, _ in sections:
        if virtual_addr <= rva < virtual_addr + size:
            return raw_addr + (rva - virtual_addr)
    raise ValueError(f"PE RVA 0x{rva:x} is outside all sections")


def parse_pe_named_exports(dll_path: Path) -> dict[str, str]:
    pe = Path(dll_path).read_bytes()
    parsed = _parse_pe64_sections(pe)
    if parsed is None:
        raise ValueError(f"Not a valid PE32+ binary: {dll_path}")
    pe_offset, sections = parsed
    export_rva, _ = struct.unpack_from("<II", pe, pe_offset + 24 + 112)
    if not export_rva:
        raise ValueError(f"PE binary has no export directory: {dll_path}")
    export_off = _rva_to_offset(sections, export_rva)
    _, name_count = struct.unpack_from("<II", pe, export_off + 20)
    funcs_rva, names_rva, ordinals_rva = struct.unpack_from("<III", pe, export_off + 28)
    funcs_off = _rva_to_offset(sections, funcs_rva)
    names_off = _rva_to_offset(sections, names_rva)
    ordinals_off = _rva_to_offset(sections, ordinals_rva)
    exports: dict[str, str] = {}
    for index in range(name_count):
        name_rva, = struct.unpack_from("<I", pe, names_off + 4 * index)
        ordinal_index, = struct.unpack_from("<H", pe, ordinals_off + 2 * index)
        func_rva, = struct.unpack_from("<I", pe, funcs_off + 4 * ordinal_index)
        start = _rva_to_offset(sections, name_rva)
        end = pe.index(b"\0", start)
        name = pe[start:end].decode("ascii")
        executable = any(
            va <= func_rva < va + sz and (flags & 0x20000000)
            for va, sz, _, flags in sections
        )
        exports[name] = "code" if executable else "data"
    return exports


def find_windows_pe_ordinal_imports(binary_path: Path, dll_name: str = "tier0.dll") -> list[int]:
    pe = Path(binary_path).read_bytes()
    parsed = _parse_pe64_sections(pe)
    if parsed is None:
        return []
    pe_offset, sections = parsed
    import_rva, _ = struct.unpack_from("<II", pe, pe_offset + 24 + 120)
    if not import_rva:
        return []
    desc_off = _rva_to_offset(sections, import_rva)
    target = dll_name.lower()
    ordinals: list[int] = []
    while desc_off + 20 <= len(pe):
        orig_first, _, _, name_rva, first = struct.unpack_from("<IIIII", pe, desc_off)
        desc_off += 20
        if orig_first == 0 and name_rva == 0 and first == 0:
            break
        start = _rva_to_offset(sections, name_rva)
        end = pe.index(b"\0", start)
        if pe[start:end].decode("ascii", errors="replace").lower() != target:
            continue
        thunk_rva = orig_first or first
        if not thunk_rva:
            continue
        thunk_off = _rva_to_offset(sections, thunk_rva)
        while thunk_off + 8 <= len(pe):
            thunk, = struct.unpack_from("<Q", pe, thunk_off)
            thunk_off += 8
            if thunk == 0:
                break
            if thunk & (1 << 63):
                ordinals.append(thunk & 0xFFFF)
    return ordinals


def assert_no_ordinal_tier0_imports(binary_path: Path) -> None:
    ordinals = find_windows_pe_ordinal_imports(binary_path, "tier0.dll")
    if ordinals:
        sample = ", ".join(str(value) for value in ordinals[:8])
        raise ValueError(
            f"Windows binary imports tier0.dll by ordinal ({len(ordinals)} entries, e.g. {sample}): {binary_path}"
        )


def package_plugin(repo: Path, platform: str, bin_dir: Path, sdk_source: Path, archive: Path,
                   *, stage: Path | None = None, replace: bool = False) -> None:
    name, magic = BINARIES[platform]
    binary = bin_dir / name
    with binary.open("rb") as stream:
        if stream.read(len(magic)) != magic:
            raise ValueError(f"Binary does not match {platform}: {binary}")
    if platform == "windows-x64":
        assert_no_ordinal_tier0_imports(binary)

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
