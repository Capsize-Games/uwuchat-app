"""Self-test flag routing for the companion entry point."""
import unittest
from unittest.mock import patch

from uwuchat_companion import app


class SelfTestFlagTests(unittest.TestCase):
    def test_self_test_skips_origin_requirement(self):
        with patch.object(app, "run_self_test",
                          return_value=0) as run:
            self.assertEqual(app.main(["--self-test"]), 0)
        run.assert_called_once_with()

    def test_missing_origin_uses_this_computers_uwuchat(self):
        local = "http://127.0.0.1:8188"
        with patch.object(app, "default_origin",
                          return_value=local) as default, \
                patch.object(app, "_run_window",
                             return_value=0) as run:
            self.assertEqual(app.main([]), 0)
        default.assert_called_once_with()
        run.assert_called_once_with(local, local, local, "show")

    def test_named_origin_wins_over_local_default(self):
        named = "https://chat.example"
        with patch.object(app, "default_origin") as default, \
                patch.object(app, "_run_window",
                             return_value=0) as run:
            self.assertEqual(app.main(["--origin", named]), 0)
        default.assert_not_called()
        run.assert_called_once_with(named, named, named, "show")

    def test_bad_origin_still_fails(self):
        with patch.object(app, "_run_window") as run:
            self.assertEqual(
                app.main(["--origin", "http://chat.example"]), 2)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
