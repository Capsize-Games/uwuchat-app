import unittest

from uwuchat_companion.origin import default_api_origin, normalize_origin


class OriginTests(unittest.TestCase):
    def test_accepts_https_and_loopback_http(self):
        self.assertEqual(
            normalize_origin("https://uwuchat.example/"),
            "https://uwuchat.example",
        )
        self.assertEqual(
            normalize_origin("http://127.0.0.1:5173"),
            "http://127.0.0.1:5173",
        )
        self.assertEqual(
            normalize_origin("http://[::1]:5173"),
            "http://[::1]:5173",
        )

    def test_rejects_untrusted_origins_and_url_state(self):
        invalid = [
            "http://uwuchat.example",
            "file:///tmp/page",
            "https://x.test/login",
            "https://user:secret@x.test",
            "https://x.test/?token=secret",
        ]
        for origin in invalid:
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                normalize_origin(origin)

    def test_api_origin_defaults_for_local_and_hosted_sites(self):
        self.assertEqual(
            default_api_origin("http://127.0.0.1:5173"),
            "http://127.0.0.1:8080",
        )
        self.assertEqual(
            default_api_origin("https://chat.example"),
            "https://chat.example",
        )
