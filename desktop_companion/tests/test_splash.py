"""Behavior checks for the startup loading splash."""

import unittest

from PySide6.QtWidgets import QApplication
from uwuchat_companion.splash import LoadingSplash


class SplashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_splash_shows_product_name_and_status(self):
        splash = LoadingSplash()
        splash.show()
        self.assertTrue(splash.isVisible())
        self.assertEqual(splash.windowTitle(), "UwUchat")
        self.assertEqual(splash.name_label.text(), "UwUchat")
        self.assertEqual(splash.status_label.text(), "Loading…")
        splash.set_status("Opening…")
        self.assertEqual(splash.status_label.text(), "Opening…")
        splash.close()
        self.assertTrue(splash.isHidden())


if __name__ == "__main__":
    unittest.main()
