import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "build_paired.py"
sys.path.insert(0, str(SCRIPT.parent))
import build_paired as MODULE


class ReachedConfigure(Exception):
    pass


class PairedBuildSourceTests(unittest.TestCase):
    def test_generated_include_contains_checked_in_sdk_header(self):
        header = MODULE.GENERATED_INCLUDE / "s2sdk/s2sdk.hpp"
        self.assertTrue(header.is_file(), f"Missing checked-in S2SDK header: {header}")

    def test_windows_packaging_uses_supplied_sdk_and_explicit_output_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            source, build, game_bin = (root / name for name in ("build/source", "cmake", "game-bin"))
            for directory in (source, build, game_bin):
                directory.mkdir(parents=True)
            (source / "plugify-plugin-s2sdk.pplugin.in").touch()
            for rel in ("LICENSE", "external/lib/LICENSE.md", "external/lib/build/LICENSE", ".git/COPYING"):
                license_file = source / rel
                license_file.parent.mkdir(parents=True, exist_ok=True)
                license_file.write_text(rel, encoding="utf-8")
            (build / "CMakeCache.txt").write_text("CMAKE_GENERATOR:INTERNAL=Visual Studio 18 2026\n", encoding="utf-8")
            (game_bin / "tier0.dll").touch()
            repo = root / "repo"
            (repo / "gamedata").mkdir(parents=True)
            for path in ("LICENSE", "imomoe_server_fixes.pplugin", "gamedata/imomoe_server_fixes.jsonc"):
                (repo / path).write_text(f"plugin {path}", encoding="utf-8")
            work = root / "explicit" / "smoke"
            checked_policy = False

            def run(command):
                nonlocal checked_policy
                if command[:2] == ["cmake", "-S"]:
                    self.assertEqual(command[5:9], ["-G", "Visual Studio 18 2026", "-A", "x64"])
                    self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR={source / 'external/sourcesdk/public'}", command)
                    self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_BUILD_DIR={build}", command)
                    expected = "policy" if "-DSERVER_FIXES_CALLBACK_TESTS=ON" in command else "production"
                    self.assertEqual(command[3:5], ["-B", work / expected])
                    if expected == "production":
                        self.assertTrue(checked_policy, "run paired Release CTest before configuring the package")
                elif command[0] == "ctest":
                    self.assertEqual(command[1:5], ["--test-dir", work / "policy", "--build-config", "Release"])
                    self.assertIn("--no-tests=error", command)
                    checked_policy = True
                elif command[:3] == ["cmake", "--build", work / "production"]:
                    binary = work / "production/bin/imomoe-server-fixes.dll"
                    binary.parent.mkdir(parents=True)
                    binary.write_bytes(b"MZ test DLL")

            argv = [str(SCRIPT), "--sdk-source", str(source), "--sdk-build", str(build),
                    "--cs2-bin", str(game_bin), "--work-dir", str(work)]
            with (patch.object(os, "environ", {}),
                  patch.object(MODULE.sys, "argv", argv),
                  patch.object(MODULE.sys, "platform", "win32"),
                  patch.object(MODULE, "ROOT", repo),
                  patch.object(MODULE, "LOG_DIR", None),
                  patch.object(MODULE, "run", run)):
                MODULE.main()

            plugin = "game/csgo/addons/plugify/envs/imomoe_server_fixes"
            expected = {
                "bin/imomoe-server-fixes.dll": b"MZ test DLL",
                "imomoe_server_fixes.pplugin": b"plugin imomoe_server_fixes.pplugin",
                "gamedata/imomoe_server_fixes.jsonc": b"plugin gamedata/imomoe_server_fixes.jsonc",
                "LICENSE": b"plugin LICENSE",
                "THIRD_PARTY/LICENSE": b"LICENSE",
                "THIRD_PARTY/external/lib/LICENSE.md": b"external/lib/LICENSE.md",
            }
            with zipfile.ZipFile(work / "imomoe-server-fixes-windows-x64-smoke.zip") as archive:
                self.assertEqual(set(archive.namelist()), {f"{plugin}/{rel}" for rel in expected})
                for rel, contents in expected.items():
                    self.assertEqual(archive.read(f"{plugin}/{rel}"), contents)
                    self.assertEqual((work / "package" / plugin / rel).read_bytes(), contents)
            self.assertFalse((repo / "dist").exists())

    def test_paired_session_paths_and_generator_precedence(self):
        cases = (
            ("unset", ("repo", "main", "shared"), "repo"),
            ("blank", ("main", "shared"), "main"),
            ("shared", ("repo", "main", "shared"), "shared"),
            ("shared", ("repo", "main"), "repo"),
            ("shared", ("main",), "main"),
            ("explicit", ("shared", "explicit"), "explicit"),
            ("external", ("shared",), "shared"),
            ("standalone-external", ("repo",), "repo"),
            ("local-sdk", ("main",), "main"),
            ("shared-session", ("shared",), "shared"),
            ("shared-cache", ("shared",), "shared"),
        )
        for layout, available, selected in cases:
            with self.subTest(layout=layout, available=available), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                repo, main, shared, game_bin = (root / name for name in ("repo", "funrounds", "shared", "game-bin"))
                (main / "runtime").mkdir(parents=True)
                (main / "runtime/s2sdk.json").touch()
                game_bin.mkdir()
                (game_bin / "tier0.dll").touch()
                suffix = "plugify-gen-v1.2.15/plugify-gen.exe"
                generators = {"repo": repo / ".work/tools" / suffix, "main": main / ".work/tools" / suffix,
                              "shared": shared / "tools" / suffix, "explicit": root / "custom.exe"}
                for key in available:
                    generators[key].parent.mkdir(parents=True, exist_ok=True)
                    generators[key].touch()
                env = {}
                work, sdk_work = repo / ".work", main / ".work"
                if layout == "blank":
                    env["IMOMOE_WORK_ROOT"] = " \t "
                elif layout not in ("unset", "standalone-external", "local-sdk"):
                    env["IMOMOE_WORK_ROOT"] = f"  {shared / '..' / shared.name}  "
                    work = sdk_work = shared / "sessions"
                work /= "serverfixes-test"
                sdk_work /= "serverfixes-sdk-test"

                argv = [str(SCRIPT), "--funrounds-source", str(main), "--cs2-bin", str(game_bin),
                        "--work-name", "test"]
                if layout == "explicit":
                    argv += ["--generator", str(generators["explicit"])]
                if layout in ("external", "standalone-external", "local-sdk", "shared-session", "shared-cache"):
                    work = {"local-sdk": main / ".work", "shared-session": shared / "sessions",
                            "shared-cache": shared / "cache"}.get(layout, root) / "custom-output"
                    argv[-2:] = ["--work-dir", str(work)]
                    sdk_work = work / "sdk"
                sdk = SimpleNamespace(host_name=lambda: "windows-x64")
                calls = []

                def run(command):
                    calls.append(command)
                    if command[1] == main / "scripts/build-sdk.py":
                        output = command[command.index("--work-dir") + 1] / "output"
                        output.mkdir(parents=True)
                        (output / "sdk-build.json").write_text(
                            json.dumps({"cmake_generator": "Visual Studio 17 2022"}), encoding="utf-8")
                    if command[0] == "cmake":
                        raise ReachedConfigure

                with (patch.object(os, "environ", env),
                      patch.object(MODULE.sys, "argv", argv),
                      patch.object(MODULE.sys, "platform", "win32"),
                      patch.object(MODULE, "ROOT", repo),
                      patch.object(MODULE, "LOG_DIR", None),
                      patch.object(MODULE, "load_sdk", return_value=sdk),
                      patch.object(MODULE, "run", run),
                      self.assertRaises(ReachedConfigure)):
                    MODULE.main()

                self.assertTrue((work / "logs").is_dir())
                if layout in ("external", "standalone-external"):
                    sdk_work = calls[-2][calls[-2].index("--work-dir") + 1]
                    sdk_parent = shared / "sessions" if layout == "external" else main / ".work"
                    self.assertEqual(sdk_work.parent, sdk_parent)
                self.assertEqual(calls[-2], [MODULE.sys.executable, main / "scripts/build-sdk.py",
                                             "--generator", generators[selected], "--work-dir", sdk_work])
                self.assertEqual(calls[-1][3:5], ["-B", work / "policy"])
                self.assertEqual(calls[-1][5:9], ["-G", "Visual Studio 17 2022", "-A", "x64"])
                self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_BUILD_DIR={sdk_work / 'build'}", calls[-1])
                self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR={sdk_work / 'source/external/sourcesdk/public'}",
                              calls[-1])
                if layout in ("shared", "explicit", "external", "shared-session", "shared-cache"):
                    self.assertFalse((repo / ".work/serverfixes-test").exists())
                    self.assertFalse((main / ".work/serverfixes-sdk-test").exists())

    def test_linux_container_preserves_sdk_cache_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            repo, main, game_bin = (root / name for name in ("repo", "funrounds", "game-bin"))
            shared = repo / "shared"
            work, sdk_work, source = (shared / "sessions" / name for name in
                                      ("serverfixes-test", "serverfixes-sdk-test", "resumed-source"))
            (main / "runtime").mkdir(parents=True)
            (main / "runtime/s2sdk.json").touch()
            game_bin.mkdir()
            (game_bin / "libtier0.so").touch()
            generator = shared / "tools/plugify-gen-v1.2.15/plugify-gen"
            generator.parent.mkdir(parents=True)
            generator.touch()
            argv = [str(SCRIPT), "--funrounds-source", str(main), "--cs2-bin", str(game_bin)]
            sdk = SimpleNamespace(host_name=lambda: "linux-x64", STEAMRT_BASE_IMAGE="steamrt-base")
            image_id = "sha256:" + "a" * 64
            calls = []
            generated_include = "generated-s2sdk/external/plugify/include"

            def configure(*options):
                with patch.object(MODULE.sys, "argv", [*argv, *options]), self.assertRaises(ReachedConfigure):
                    MODULE.main()
                return calls[-2:]

            def run(command):
                calls.append(command)
                if command[1] == main / "scripts/build-sdk.py":
                    output = command[command.index("--work-dir") + 1] / "output"
                    output.mkdir(parents=True)
                    (output / "sdk-build.json").write_text(
                        json.dumps({"build_environment": {"image_id": image_id}}), encoding="utf-8")
                if command[0] == "docker":
                    raise ReachedConfigure

            with (patch.object(os, "environ", {"IMOMOE_WORK_ROOT": str(shared)}),
                  patch.object(MODULE.sys, "platform", "linux"),
                  patch.object(os, "getuid", return_value=1000, create=True),
                  patch.object(os, "getgid", return_value=1000, create=True),
                  patch.object(MODULE, "ROOT", repo),
                  patch.object(MODULE, "GENERATED_INCLUDE", repo / generated_include),
                  patch.object(MODULE, "LOG_DIR", None),
                  patch.object(MODULE, "load_sdk", return_value=sdk),
                  patch.object(MODULE, "run", run)):
                resume = ["--work-name", "test", "--resume-source", str(source)]
                with (patch.object(MODULE.sys, "argv", [*argv, *resume]),
                      patch.object(MODULE.sys, "stderr", io.StringIO()) as error,
                      self.assertRaises(SystemExit)):
                    MODULE.main()
                self.assertIn(str(source), error.getvalue())
                self.assertFalse(work.exists())
                source.mkdir(parents=True)
                sdk_command, docker = configure(*resume)
                local = configure("--work-dir", str(main / ".work/custom-output"))
                os.environ["IMOMOE_WORK_ROOT"] = ""
                external = configure("--work-dir", str(root / "output"), "--generator", str(generator))

            self.assertEqual(sdk_command, [MODULE.sys.executable, main / "scripts/build-sdk.py",
                                           "--generator", generator, "--work-dir", sdk_work,
                                           "--container-image", "steamrt-base", "--resume-source", source])
            volumes = [docker[index + 1] for index, item in enumerate(docker) if item == "--volume"]
            self.assertIn(f"{work}:{work}", volumes)
            self.assertIn(f"{sdk_work}:{sdk_work}", volumes)
            self.assertIn(f"{source}:{source}:ro", volumes)
            self.assertIn(f"-DSERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR=/serverfixes/{generated_include}", docker)
            self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR={source / 'external/sourcesdk/public'}", docker)
            self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_BUILD_DIR={sdk_work / 'build'}", docker)
            cmake = docker.index("cmake")
            self.assertEqual(docker[cmake - 1], image_id)
            self.assertEqual(docker[cmake + 1:cmake + 5], ["-S", "/serverfixes", "-B", str(work / "policy")])

            for command, docker in (local, external):
                sdk_dir = command[command.index("--work-dir") + 1]
                sdk_root = "/workspace/" + sdk_dir.relative_to(main).as_posix()
                self.assertIn(f"{main}:/workspace", docker)
                self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR={sdk_root}/source/external/sourcesdk/public", docker)
                self.assertIn(f"-DSERVER_FIXES_SOURCE_SDK_BUILD_DIR={sdk_root}/build", docker)

    def test_windows_tier0_ordinal_import_validator(self):
        def make_pe(thunk_value: int) -> bytes:
            pe = bytearray(0x400)
            pe[0:2] = b"MZ"
            struct.pack_into("<I", pe, 0x3C, 0x80)
            pe[0x80:0x84] = b"PE\0\0"
            struct.pack_into("<H", pe, 0x86, 1)
            struct.pack_into("<H", pe, 0x94, 0xF0)
            struct.pack_into("<H", pe, 0x98, 0x20B)
            struct.pack_into("<II", pe, 0x98 + 120, 0x1000, 0x40)
            sec = 0x98 + 0xF0
            struct.pack_into("<IIII", pe, sec + 8, 0x200, 0x1000, 0x200, 0x200)
            struct.pack_into("<I", pe, sec + 36, 0x40000040)
            struct.pack_into("<IIIII", pe, 0x200, 0x1050, 0, 0, 0x1040, 0x1050)
            pe[0x240:0x24A] = b"tier0.dll\0"
            struct.pack_into("<Q", pe, 0x250, thunk_value)
            pe[0x262:0x26D] = b"g_pMemAlloc"
            return bytes(pe)

        with tempfile.TemporaryDirectory() as temp:
            ordinal_dll = Path(temp) / "ordinal.dll"
            named_dll = Path(temp) / "named.dll"
            ordinal_dll.write_bytes(make_pe((1 << 63) | 7))
            named_dll.write_bytes(make_pe(0x1060))
            MODULE.assert_no_ordinal_tier0_imports(named_dll)
            with self.assertRaisesRegex(ValueError, "by ordinal"):
                MODULE.assert_no_ordinal_tier0_imports(ordinal_dll)


if __name__ == "__main__":
    unittest.main()
