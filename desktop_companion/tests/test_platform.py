"""Per-OS data homes, private files, and packaged resources."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from uwuchat_companion.private_files import (
    check_private_file,
    write_private_text,
)
from uwuchat_companion.profile import (
    default_base_path,
    resolve_base_path,
)
from uwuchat_companion.resources import package_dir, package_file


class DefaultBasePathTests(unittest.TestCase):
    def test_linux_keeps_established_home(self):
        home = Path("/home/example")
        self.assertEqual(
            default_base_path("posix", {}, home),
            home / ".local" / "share" / "airunner")

    def test_windows_uses_local_app_data(self):
        home = Path("C:/Users/example")
        environ = {"LOCALAPPDATA": "C:/Users/example/AppData/Local"}
        self.assertEqual(
            default_base_path("nt", environ, home),
            Path("C:/Users/example/AppData/Local/airunner"))

    def test_windows_without_variable_falls_back_to_profile(self):
        home = Path("C:/Users/example")
        self.assertEqual(
            default_base_path("nt", {}, home),
            home / "AppData" / "Local" / "airunner")

    def test_configured_base_path_wins_on_any_os(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = str(Path(temporary) / "custom-base")
            with patch.dict(os.environ, {"AIRUNNER_BASE_PATH": target},
                            clear=False):
                self.assertEqual(resolve_base_path(), Path(target))
            self.assertTrue(Path(target).is_dir())


class PrivateFileTests(unittest.TestCase):
    def test_roundtrip_replaces_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            write_private_text(path, '{"a": 1}\n')
            write_private_text(path, '{"a": 2}\n')
            self.assertEqual(path.read_text(), '{"a": 2}\n')
            leftovers = list(Path(temporary).glob(".settings.json-*"))
            self.assertEqual(leftovers, [])

    @unittest.skipUnless(os.name == "posix", "POSIX modes only")
    def test_posix_files_are_owner_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "capsize-session.json"
            write_private_text(path, "{}\n")
            mode = stat.S_IMODE(path.stat().st_mode)
            self.assertEqual(mode, 0o600)

    @unittest.skipUnless(os.name == "posix", "POSIX modes only")
    def test_lax_posix_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "uwuchat-token"
            path.write_text("secret")
            path.chmod(0o644)
            with self.assertRaises(PermissionError):
                check_private_file(path)

    def test_windows_skips_posix_permission_calls(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "uwuchat-token"
            with patch.object(os, "name", "nt"), \
                    patch.object(os, "fchmod",
                                 side_effect=AssertionError("fchmod")), \
                    patch.object(os, "chmod",
                                 side_effect=AssertionError("chmod")):
                write_private_text(path, "secret")
                check_private_file(path)
            self.assertEqual(path.read_text(), "secret")


class ResourceTests(unittest.TestCase):
    def test_source_tree_resources_resolve(self):
        ghost = package_file("uwuchat-ghost.png")
        self.assertTrue(ghost.name.endswith(".png"))
        assets = package_dir("transcript")
        self.assertTrue((assets / "index.html").is_file())

    def test_missing_resource_fails_fast(self):
        with self.assertRaises(FileNotFoundError):
            package_file("does-not-exist.png")
        with self.assertRaises(FileNotFoundError):
            package_dir("does-not-exist")

    def test_frozen_bundle_root_is_used(self):
        with tempfile.TemporaryDirectory() as temporary:
            for layout in ("uwuchat_companion",
                           "_internal/uwuchat_companion"):
                root = Path(temporary) / layout
                root.mkdir(parents=True, exist_ok=True)
                (root / "uwuchat-ghost.png").write_bytes(b"PNG")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "_MEIPASS", temporary, create=True):
                self.assertEqual(
                    package_file("uwuchat-ghost.png"),
                    Path(temporary) / "_internal" / "uwuchat_companion"
                    / "uwuchat-ghost.png")

    def test_frozen_single_dir_bundle_root_is_used(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "uwuchat_companion"
            root.mkdir()
            (root / "uwuchat-ghost.png").write_bytes(b"PNG")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "_MEIPASS", temporary, create=True):
                self.assertEqual(
                    package_file("uwuchat-ghost.png"),
                    root / "uwuchat-ghost.png")


if __name__ == "__main__":
    unittest.main()
