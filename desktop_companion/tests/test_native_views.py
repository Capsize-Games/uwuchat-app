"""Behavior checks for native login, history, and recovery widgets."""

import json
import os
import unittest

from PySide6.QtCore import QEventLoop, QSize, QTimer
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication
from uwuchat_companion.character_view import CharacterView
from uwuchat_companion.chat_view import ChatView
from uwuchat_companion.login_view import LoginView
from uwuchat_companion.recovery_dialog import RecoveryDialog

# Software rendering for headless runs: the Vulkan GPU path SIGTRAPs
# shown WebEngine views where GBM is unavailable (exit 133 after OK).
# (Applied after imports; QtWebEngine reads flags at first use.)
_CHROMIUM_FLAGS = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
if "--disable-gpu" not in _CHROMIUM_FLAGS:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        _CHROMIUM_FLAGS + " --disable-gpu").strip()


class NativeViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self) -> None:
        self._owned_views: list[ChatView] = []

    def tearDown(self) -> None:
        for owned in self._owned_views:
            self._destroy_view(owned)
        self._owned_views = []

    def _chat_view(self) -> ChatView:
        """Create a ChatView owned through tearDown.

        Holding the view here keeps Python GC from destroying it at
        method return, so tearDown can delete the page before the
        profile. Plain GC deletes the profile first ("Release of
        profile requested but WebEnginePage still not deleted") and
        a later Chromium task can SIGTRAP the whole suite.
        """
        view = ChatView()
        self._owned_views.append(view)
        return view

    @staticmethod
    def _destroy_view(view: ChatView) -> None:
        page = view.transcript.page()
        page.deleteLater()
        QApplication.processEvents()
        QApplication.processEvents()
        view.deleteLater()
        QApplication.processEvents()
        QApplication.processEvents()

    def _size_for_scroll(self, view: ChatView) -> None:
        """Give the transcript real layout for scrollbar assertions.

        Sized via the page viewport so layout is real without ever
        showing a window (no GPU/compositor path headless).
        """
        view.set_character("UwU")
        try:
            page = view.transcript.page()
            page.setViewportSize(QSize(480, 600))
        except AttributeError:
            # Older Qt without page viewport sizing: fall back to
            # a shown window (heavier — pulls in the GPU path).
            view.show()
            view.resize(480, 640)

    def test_login_emits_identifier_and_clears_password_field(self):
        view = LoginView()
        spy = QSignalSpy(view.login_requested)
        view.identifier.setText("owner-name")
        view.password.setText("test-password")
        view._submit()
        self.assertEqual(spy.count(), 1)
        self.assertEqual(spy.at(0), ["owner-name", "test-password", False])
        self.assertEqual(view.password.text(), "")

    def test_login_status_names_the_product(self):
        view = LoginView()
        self.assertIn("UwUchat", view.status.text())

    def test_chat_passes_history_to_markdown_renderer_and_keeps_mood(self):
        view = self._chat_view()
        view.set_character("Luna")
        content = """A list:\n\n- item one\n- item two\n\n| Name | Value |\n| --- | --- |\n| UwU | 2 |\n\n```python\nprint(1)\n```\n\n$$x^2$$\n\n<script>window.compromised = true</script>"""
        view.set_history({
            "messages": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": content},
            ],
            "current_mood": {"mood": "happy", "emoji": "🙂"},
        })
        self.assertEqual(view.transcript._payload["messages"][0]["content"], "Hello")
        self.assertIn("happy", view.mood.text())
        self._wait_for_renderer(view)
        self._wait_for_script(
            view, True, "document.body.innerText.includes('item one')")
        result = self._run_javascript(view, """JSON.stringify({text:document.body.innerText,
            katex:document.querySelectorAll('.katex').length,
            tables:document.querySelectorAll('table').length,
            code:document.querySelectorAll('.code-block-pre').length,
            unsafe:window.compromised === true, ready:typeof window.renderTranscript,
            body:document.body.innerHTML, title:document.title})""")
        self.assertIn("item one", result["text"], str(result))
        self.assertIn("Name", result["text"])
        self.assertGreater(result["katex"], 0)
        self.assertGreater(result["tables"], 0)
        self.assertGreater(result["code"], 0)
        self.assertFalse(result["unsafe"])

    def test_shared_composer_sends_through_native_bridge(self):
        view = self._chat_view()
        spy = QSignalSpy(view.send_requested)
        self._wait_for_renderer(view)
        result = self._run_javascript(view, """
          const input = document.querySelector('textarea');
          const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
          setter.call(input, 'native draft');
          input.dispatchEvent(new Event('input', { bubbles: true }));
          document.querySelector('[aria-label="Send message"]').click();
          JSON.stringify({value: input.value, max: input.maxLength,
            enabled: !document.querySelector('[aria-label="Send message"]').disabled,
            bridge: Boolean(window.nativeComposer), qt: Boolean(window.qt),
            transport: Boolean(window.qt?.webChannelTransport),
            qwebchannel: typeof window.QWebChannel});
        """)
        if spy.count() == 0:
            spy.wait(2000)
        self.assertEqual(spy.count(), 1, str(result))
        self.assertEqual(spy.at(0), ["native draft"])
        self.assertEqual(result["max"], 2000)

    def test_messages_render_round_avatars_per_side(self):
        view = self._chat_view()
        view.set_character("UwU")
        view.set_history({"messages": [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]})
        self._wait_for_renderer(view)
        script = "String(document.querySelector('.avatar img')?.currentSrc)"
        self._wait_for_script(view, True, script + ".includes('bot-avatar')")
        result = self._run_javascript(view, """JSON.stringify({
            avatars: document.querySelectorAll('.avatar').length,
            rows: document.querySelectorAll('.row').length,
            userInitial: document.querySelector('.row.user .avatar')
                .textContent,
            botImg: document.querySelector('.row.assistant .avatar img')
                .currentSrc})""")
        self.assertEqual(result["avatars"], 2, str(result))
        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["userInitial"], "Y")
        self.assertIn("bot-avatar", result["botImg"])

    def test_thinking_bubble_appears_without_layout_label(self):
        view = self._chat_view()
        view.set_character("UwU")
        self._wait_for_renderer(view)
        view._send("hello")
        self.assertTrue(view.transcript._payload["thinking"])
        view.set_busy(True)
        self.assertFalse(hasattr(view, "status"))
        self.assertEqual(view.transcript._payload["send_error"], "")
        self._wait_for_script(view, 3)
        shown = self._run_javascript(view, """JSON.stringify({dots:
            document.querySelectorAll('.message.typing .dots i')
            .length})""")
        self.assertEqual(shown["dots"], 3, str(shown))
        view.set_history({"messages": [
            {"role": "user", "content": "hello"},
        ]})
        self.assertFalse(view.transcript._payload["thinking"])
        self._wait_for_script(view, 0)
        hidden = self._run_javascript(view, """JSON.stringify({typing:
            document.querySelectorAll('.message.typing').length})""")
        self.assertEqual(hidden["typing"], 0, str(hidden))

    def test_thinking_status_replaces_typing_dots(self):
        view = self._chat_view()
        view.set_character("UwU")
        self._wait_for_renderer(view)
        view._send("hello")
        view.set_thinking_status("Checking available tools…")
        self.assertEqual(
            view.transcript._payload["thinking_status"],
            "Checking available tools…",
        )
        # Assert on the waited value itself: a render can replace the
        # typing node between a match and a second read, which used to
        # surface as an empty JSON payload. A set status renders as a
        # pill instead of the dots (dots cover the no-status case in
        # the bubble test above).
        script = (
            "JSON.stringify({status: document.querySelector"
            "('.message.typing .status-pill')?.textContent"
            " ?? null,"
            " dots: document.querySelectorAll"
            "('.message.typing .dots i').length})"
        )
        raw = self._wait_for_script(
            view, '{"status":"Checking available tools…","dots":0}',
            script)
        self.assertIsInstance(
            raw, str, f"typing status never rendered: {raw!r}")
        shown = json.loads(raw)
        self.assertEqual(shown["status"], "Checking available tools…")
        self.assertEqual(shown["dots"], 0, str(shown))
        view.set_history({"messages": [
            {"role": "user", "content": "hello"},
        ]})
        self.assertEqual(view.transcript._payload["thinking_status"], "")

    def test_enter_sends_and_shift_enter_does_not_send(self):
        view = self._chat_view()
        self._wait_for_renderer(view)
        self._run_javascript(view, """(() => {
            const el = document.querySelector(
                '.nativeComposer textarea');
            const setter = Object.getOwnPropertyDescriptor(
                window.HTMLTextAreaElement.prototype,
                'value').set;
            setter.call(el, 'hello');
            el.dispatchEvent(new Event('input', {bubbles: true}));
            return true;
        })()""")
        sent = self._run_javascript(view, """JSON.stringify((() => {
            window.nativeComposer = {sendMessage: (text) => {
                window.__sent = text;
            }};
            const el = document.querySelector(
                '.nativeComposer textarea');
            el.dispatchEvent(new KeyboardEvent('keydown',
                {key: 'Enter', bubbles: true, cancelable: true}));
            return {sent: window.__sent ?? null};
        })())""")
        self.assertEqual(sent["sent"], "hello")
        held = self._run_javascript(view, """JSON.stringify((() => {
            window.__sent = null;
            window.nativeComposer = {sendMessage: (text) => {
                window.__sent = text;
            }};
            const el = document.querySelector(
                '.nativeComposer textarea');
            el.dispatchEvent(new KeyboardEvent('keydown',
                {key: 'Enter', shiftKey: true, bubbles: true,
                 cancelable: true}));
            return {sent: window.__sent ?? null};
        })())""")
        self.assertIsNone(held["sent"])

    def _long_thread(self, count=30, start=0):
        return [
            {"role": "user" if i % 2 == 0 else "assistant",
             "content": f"message {i}\n\n" + "lorem ipsum "
                        "dolor sit amet. " * 20}
            for i in range(start, start + count)
        ]

    def test_long_thread_autoscrolls_to_bottom(self):
        view = self._chat_view()
        self._size_for_scroll(view)
        self._wait_for_renderer(view)
        view.set_history({"messages": self._long_thread()})
        self._wait_for_script(
            view, True,
            "((m) => m.scrollHeight > m.clientHeight && "
            "m.scrollTop + m.clientHeight >= m.scrollHeight - 2)"
            "(document.querySelector('main'))")
        state = self._run_javascript(view, """JSON.stringify(((m) => ({
            overflow: m.scrollHeight > m.clientHeight,
            stuck: m.scrollTop + m.clientHeight >=
                m.scrollHeight - 2,
        }))(document.querySelector('main')))""")
        self.assertTrue(state["overflow"], str(state))
        self.assertTrue(state["stuck"], str(state))

    def test_scrolled_up_thread_preserves_position(self):
        view = self._chat_view()
        self._size_for_scroll(view)
        self._wait_for_renderer(view)
        base = self._long_thread()
        view.set_history({"messages": base})
        self._wait_for_script(
            view, True,
            "((m) => m.scrollHeight > m.clientHeight && "
            "m.scrollTop + m.clientHeight >= m.scrollHeight - 2)"
            "(document.querySelector('main'))")
        self._run_javascript(
            view, "document.querySelector('main').scrollTop = 0; true")
        self._wait_for_settled_scroll(view)
        view.set_history({"messages": base + [
            {"role": "assistant", "content": "fresh reply " * 50},
        ]})
        self._wait_for_script(
            view, True,
            "document.body.innerText.includes('fresh reply')")
        state = self._run_javascript(view, """JSON.stringify(((m) => ({
            top: m.scrollTop,
            overflow: m.scrollHeight > m.clientHeight,
        }))(document.querySelector('main')))""")
        self.assertTrue(state["overflow"], str(state))
        self.assertEqual(state["top"], 0)

    def test_send_failure_shows_in_flow_error_and_keeps_draft(self):
        view = self._chat_view()
        view.set_character("UwU")
        self._wait_for_renderer(view)
        view._send("hello")
        self.assertTrue(view.transcript._payload["thinking"])
        view.show_error("boom")
        self.assertFalse(view.transcript._payload["thinking"])
        self.assertEqual(view.transcript._payload["send_error"], "boom")
        payload = view.transcript._payload["messages"]
        self.assertEqual(payload[-1]["content"], "hello")
        self._wait_for_script(
            view, "boom",
            "document.querySelector('.message.send-error')"
            "?.textContent")
        failed = self._run_javascript(view, """JSON.stringify({failed:
            document.querySelectorAll('.row.user.failed').length})""")
        self.assertEqual(failed["failed"], 1, str(failed))

    def test_failed_send_survives_refresh_until_success(self):
        view = self._chat_view()
        view._send("hello")
        view.show_error("boom")
        view.set_history({"messages": []})
        payload = view.transcript._payload["messages"]
        self.assertEqual(payload[-1]["content"], "hello")
        self.assertEqual(view.transcript._payload["send_error"], "boom")
        view.accept_send({"messages": [
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi"},
        ]})
        payload = view.transcript._payload["messages"]
        self.assertEqual(len(payload), 2)
        self.assertEqual(view.transcript._payload["send_error"], "")

    def _wait_for_renderer(self, view):
        loop = QEventLoop()
        deadline = QTimer()
        deadline.setSingleShot(True)
        deadline.timeout.connect(loop.quit)
        deadline.start(8000)
        self._poll_renderer(view, loop)
        loop.exec()

    def _poll_renderer(self, view, loop):
        view.transcript.page().runJavaScript("Boolean(window.renderTranscript)",
                                             lambda ready: self._renderer_ready(ready, view, loop))

    def _renderer_ready(self, ready, view, loop):
        if ready:
            loop.quit()
        else:
            QTimer.singleShot(100, lambda: self._poll_renderer(view, loop))

    def _wait_for_script(self, view, expected, script=None):
        """Poll until the script result equals expected; return the last."""
        dots = "document.querySelectorAll('.message.typing .dots i').length"
        loop = QEventLoop()
        seen: list = []
        deadline = QTimer()
        deadline.setSingleShot(True)
        deadline.timeout.connect(loop.quit)
        deadline.start(8000)
        self._poll_script(view, loop, expected, script or dots, seen)
        loop.exec()
        return seen[-1] if seen else None

    def _poll_script(self, view, loop, expected, script, seen):
        def ready(found):
            seen.append(found)
            if found == expected:
                loop.quit()
            else:
                QTimer.singleShot(
                    100, lambda: self._poll_script(
                        view, loop, expected, script, seen))
        view.transcript.page().runJavaScript(script, ready)

    def _wait_for_settled_scroll(self, view, rounds=5):
        """Wait until main reports scrollTop 0 on spaced polls.

        The transcript smooth-scrolls, so one zero readback can land
        before the scroll handler commits; only spaced zeros mean the
        app observed the scrolled-up state.
        """
        script = "document.querySelector('main').scrollTop"
        for _ in range(rounds):
            top = self._wait_for_script(view, 0, script)
            self.assertEqual(top, 0, f"scroll did not settle: {top!r}")
            QTest.qWait(100)

    def _run_javascript(self, view, script):
        loop = QEventLoop()
        result = []
        view.transcript.page().runJavaScript(script, lambda value: (result.append(value), loop.quit()))
        QTimer.singleShot(8000, loop.quit)
        loop.exec()
        self.assertTrue(result, "Transcript JavaScript did not return")
        return json.loads(result[0]) if isinstance(result[0], str) else result[0]

    def test_recovery_key_needs_explicit_save_before_continue(self):
        dialog = RecoveryDialog("manage")
        dialog._show_key("one-time-secret", "key_create")
        self.assertEqual(dialog.key_edit.text(), "one-time-secret")
        self.assertFalse(dialog.done_button.isEnabled())
        dialog.saved.setChecked(True)
        self.assertTrue(dialog.done_button.isEnabled())
        dialog.close()
        self.assertEqual(dialog.key_edit.text(), "")


class CharacterGenerationViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_generate_button_emits_request(self):
        view = CharacterView()
        spy = QSignalSpy(view.generate_requested)
        view.generate_button.click()
        self.assertEqual(spy.count(), 1)

    def test_generating_disables_actions_and_reports(self):
        view = CharacterView()
        view.show_generating()
        self.assertFalse(view.generate_button.isEnabled())
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertIn("Creating", view.status.text())
        view.show_error("quota reached")
        self.assertTrue(view.generate_button.isEnabled())
        self.assertEqual(view.status.text(), "quota reached")


if __name__ == "__main__":
    unittest.main()
