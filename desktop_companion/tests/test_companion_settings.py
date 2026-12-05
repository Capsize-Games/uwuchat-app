import tempfile
import unittest
from pathlib import Path

from uwuchat_companion.companion_settings import (
    display_name,
    save_display_name,
)


class DisplayNameTests(unittest.TestCase):
    def test_default_display_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(display_name(Path(temporary)), "You")

    def test_save_and_load_display_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            save_display_name(base, "  Kai  ")
            self.assertEqual(display_name(base), "Kai")

    def test_rejects_blank_and_long_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            with self.assertRaises(ValueError):
                save_display_name(base, "   ")
            with self.assertRaises(ValueError):
                save_display_name(base, "x" * 41)
            self.assertEqual(display_name(base), "You")


class RetiredImageKeyTests(unittest.TestCase):
    def test_save_prunes_stale_image_keys(self):
        import json

        from uwuchat_companion.profile import companion_directory

        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            directory = companion_directory(base)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "settings.json").write_text(json.dumps({
                "theme_name": "Mint", "image_steps": 9,
                "image_width": 512, "image_height": 512,
            }))
            save_display_name(base, "Kai")
            stored = json.loads(
                (directory / "settings.json").read_text())
            self.assertEqual(stored["display_name"], "Kai")
            self.assertEqual(stored["theme_name"], "Mint")
            for key in ("image_steps", "image_width", "image_height"):
                self.assertNotIn(key, stored)


if __name__ == "__main__":
    unittest.main()
