"""Attach generated-image bytes and save them through Qt dialogs."""

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from uwuchat_companion import generated_images
from uwuchat_companion.generated_images import attach_generated_images
from uwuchat_companion.image_bridge import (
    ImageBridge,
    decode_data_url,
    sanitize_filename,
)
from uwuchat_companion.transcript_view import _safe_messages

_FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
_DATA_URL = "data:image/png;base64," + base64.b64encode(_FAKE_PNG).decode()
_IMAGE_ID = "20240102/chat_11_ab12cd34.png"


def _entry(**overrides):
    """Return one thread entry carrying a generated image id."""
    entry = {
        "role": "assistant",
        "content": "caption",
        "generated_image_id": _IMAGE_ID,
    }
    entry.update(overrides)
    return entry


class _FakeResponse:
    """Context-managed stand-in for an HTTP response."""

    def __init__(self, raw: bytes):
        self._raw = raw

    def read(self, size: int = -1) -> bytes:
        return self._raw[:size] if size >= 0 else self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    """Opener stand-in returning one canned body."""

    def __init__(self, raw: bytes):
        self._raw = raw

    def open(self, request, timeout=None):
        del request, timeout
        return _FakeResponse(self._raw)


class AttachTests(unittest.TestCase):
    def setUp(self) -> None:
        generated_images._clear_cache()

    def test_attaches_fetched_png_as_data_url(self):
        with patch.object(generated_images, "_fetch_png",
                          return_value=_FAKE_PNG) as fetch:
            messages = [_entry()]
            attach_generated_images(messages)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(messages[0]["image_data_url"], _DATA_URL)

    def test_skips_entries_without_image_id(self):
        with patch.object(generated_images, "_fetch_png") as fetch:
            messages = [{"role": "user", "content": "hi"}]
            attach_generated_images(messages)
        self.assertEqual(fetch.call_count, 0)
        self.assertNotIn("image_data_url", messages[0])

    def test_skips_entries_with_existing_data_url(self):
        with patch.object(generated_images, "_fetch_png") as fetch:
            messages = [_entry(image_data_url=_DATA_URL)]
            attach_generated_images(messages)
        self.assertEqual(fetch.call_count, 0)
        self.assertEqual(messages[0]["image_data_url"], _DATA_URL)

    def test_rejects_unsafe_ids_without_fetching(self):
        bad = [
            "../20240102/chat_11_x.png",
            "20240102/chat_11_x.jpg",
            "20240102/avatar.png",
            "2024-01-02/chat_11_x.png",
            "20240102/..\\chat_11_x.png",
            "20240102/sub/chat_11_x.png",
            "",
            None,
            123,
        ]
        with patch.object(generated_images, "_fetch_png") as fetch:
            messages = [_entry(generated_image_id=value) for value in bad]
            attach_generated_images(messages)
        self.assertEqual(fetch.call_count, 0)
        for message in messages:
            self.assertNotIn("image_data_url", message)

    def test_failed_fetch_leaves_entry_unchanged(self):
        with patch.object(generated_images, "_fetch_png",
                          return_value=None):
            messages = [_entry()]
            attach_generated_images(messages)
        self.assertNotIn("image_data_url", messages[0])

    def test_raising_fetch_never_propagates(self):
        with patch.object(generated_images, "_fetch_png",
                          side_effect=RuntimeError("down")):
            messages = [_entry(), "nope", None]
            attach_generated_images(messages)
        self.assertNotIn("image_data_url", messages[0])

    def test_ignores_non_list_payloads(self):
        attach_generated_images(None)
        attach_generated_images({"messages": []})

    def test_second_attach_serves_from_cache(self):
        with patch.object(generated_images, "_fetch_png",
                          return_value=_FAKE_PNG) as fetch:
            attach_generated_images([_entry()])
            attach_generated_images([_entry()])
        self.assertEqual(fetch.call_count, 1)

    def test_cache_evicts_oldest_entry(self):
        with patch.object(generated_images, "_fetch_png",
                          return_value=_FAKE_PNG) as fetch:
            with patch.object(generated_images, "_CACHE_SIZE", 2):
                first = "20240102/chat_11_aa.png"
                second = "20240102/chat_11_bb.png"
                third = "20240102/chat_11_cc.png"
                for image_id in (first, second, third):
                    attach_generated_images(
                        [_entry(generated_image_id=image_id)]
                    )
                attach_generated_images(
                    [_entry(generated_image_id=first)]
                )
        self.assertEqual(fetch.call_count, 4)


class FetchTests(unittest.TestCase):
    def test_auth_failure_returns_none(self):
        with patch("uwuchat_api_client.auth.token", side_effect=RuntimeError("x")):
            self.assertIsNone(generated_images._fetch_png(_IMAGE_ID))

    def test_request_carries_auth_header(self):
        seen = {}

        def _capture(request):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            return _FAKE_PNG

        with patch("uwuchat_api_client.auth.token", return_value="v-1"), \
                patch("uwuchat_api_client.auth.base_url",
                      return_value="http://127.0.0.1:8080"), \
                patch.object(generated_images, "_read_png",
                             side_effect=_capture):
            generated_images._fetch_png(_IMAGE_ID)
        self.assertEqual(
            seen["url"],
            "http://127.0.0.1:8080/api/v1/uwuchat/images/" + _IMAGE_ID,
        )
        self.assertEqual(seen["auth"], "Bearer v-1")

    def test_transport_disables_proxies_and_redirects(self):
        from urllib.request import HTTPRedirectHandler, ProxyHandler

        from uwuchat_companion.generated_images import _NoRedirect

        calls = {}

        def _capture(*handlers):
            calls["handlers"] = handlers
            return _FakeOpener(_FAKE_PNG)

        request = generated_images.Request("http://127.0.0.1:8080/x")
        with patch.object(generated_images, "build_opener",
                          side_effect=_capture):
            generated_images._read_png(request)
        kinds = [type(item) for item in calls["handlers"]]
        self.assertIn(ProxyHandler, kinds)
        self.assertTrue(any(issubclass(k, HTTPRedirectHandler)
                            for k in kinds))
        self.assertIn(_NoRedirect, kinds)

    def test_non_png_body_is_rejected(self):
        with patch.object(generated_images, "build_opener",
                          return_value=_FakeOpener(b"GIF89a...")):
            request = generated_images.Request("http://127.0.0.1:8080/x")
            self.assertIsNone(generated_images._read_png(request))

    def test_oversize_body_is_rejected(self):
        big = b"\x89PNG\r\n\x1a\n" + b"\x00" * 15_000_000
        with patch.object(generated_images, "build_opener",
                          return_value=_FakeOpener(big)):
            request = generated_images.Request("http://127.0.0.1:8080/x")
            self.assertIsNone(generated_images._read_png(request))

    def test_http_error_returns_none(self):
        from urllib.error import URLError

        class _Broken:
            def open(self, request, timeout=None):
                raise URLError("down")

        with patch.object(generated_images, "build_opener",
                          return_value=_Broken()):
            request = generated_images.Request("http://127.0.0.1:8080/x")
            self.assertIsNone(generated_images._read_png(request))


class BridgeHelperTests(unittest.TestCase):
    def test_decode_round_trip(self):
        self.assertEqual(decode_data_url(_DATA_URL), _FAKE_PNG)

    def test_decode_rejects_non_data_urls(self):
        self.assertIsNone(decode_data_url("http://x/y.png"))
        self.assertIsNone(decode_data_url("data:text/plain,hi"))
        self.assertIsNone(decode_data_url("data:image/png;base64,!!!"))
        self.assertIsNone(decode_data_url(None))

    def test_sanitize_strips_directories(self):
        self.assertEqual(
            sanitize_filename("../../etc/passwd"), "passwd.png"
        )
        self.assertEqual(sanitize_filename(""), "generated-image.png")
        self.assertEqual(
            sanitize_filename("chat_11_ab12cd34.png"),
            "chat_11_ab12cd34.png",
        )


class SaveImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_save_writes_decoded_png(self):
        from PySide6.QtTest import QSignalSpy

        bridge = ImageBridge()
        saved = QSignalSpy(bridge.saved)
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "out.png")
            dialog = (target, "PNG image (*.png)")
            with patch("uwuchat_companion.image_bridge.QFileDialog") as qt:
                qt.getSaveFileName.return_value = dialog
                bridge.saveImage(_DATA_URL, "chat_11_x.png")
            self.assertEqual(Path(target).read_bytes(), _FAKE_PNG)
        self.assertEqual(saved.count(), 1)

    def test_cancel_emits_no_signal(self):
        from PySide6.QtTest import QSignalSpy

        bridge = ImageBridge()
        saved = QSignalSpy(bridge.saved)
        failed = QSignalSpy(bridge.failed)
        with patch("uwuchat_companion.image_bridge.QFileDialog") as qt:
            qt.getSaveFileName.return_value = ("", "")
            bridge.saveImage(_DATA_URL, "chat_11_x.png")
        self.assertEqual(saved.count(), 0)
        self.assertEqual(failed.count(), 0)

    def test_invalid_data_url_emits_failed(self):
        from PySide6.QtTest import QSignalSpy

        bridge = ImageBridge()
        failed = QSignalSpy(bridge.failed)
        bridge.saveImage("not-a-data-url", "chat_11_x.png")
        self.assertEqual(failed.count(), 1)


class SafeMessageTests(unittest.TestCase):
    def test_image_fields_pass_through_capped(self):
        messages = _safe_messages([{
            "role": "assistant",
            "content": "caption",
            "generated_image_id": "i" * 200,
            "generated_image_prompt": "p" * 600,
            "generated_image_model": "m" * 300,
            "image_data_url": _DATA_URL,
            "session_id": "drop-me",
        }])
        entry = messages[0]
        self.assertEqual(entry["generated_image_id"], "i" * 128)
        self.assertEqual(entry["generated_image_prompt"], "p" * 500)
        self.assertEqual(entry["generated_image_model"], "m" * 200)
        self.assertEqual(entry["image_data_url"], _DATA_URL)
        self.assertNotIn("session_id", entry)

    def test_non_png_data_url_is_dropped(self):
        messages = _safe_messages([{
            "role": "assistant",
            "content": "x",
            "image_data_url": "data:text/html,<b>hi</b>",
        }])
        self.assertNotIn("image_data_url", messages[0])


if __name__ == "__main__":
    unittest.main()
