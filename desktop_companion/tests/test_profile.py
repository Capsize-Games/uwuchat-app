import os
import stat
import tempfile
import unittest
from pathlib import Path

from uwuchat_companion.profile import companion_directory, token_file_path


class ProfileTests(unittest.TestCase):
    def test_companion_directory_is_private_and_scoped(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            expected = base / "uwuchat-companion"
            self.assertEqual(companion_directory(base), expected)
            self.assertEqual(token_file_path(base), expected / "uwuchat-token")
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(expected.stat().st_mode), 0o700)
                self.assertEqual(expected.stat().st_uid, os.getuid())

    def test_profile_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            target = base / "target"
            target.mkdir()
            (base / "uwuchat-companion").symlink_to(
                target,
                target_is_directory=True,
            )
            with self.assertRaises(PermissionError):
                companion_directory(base)
