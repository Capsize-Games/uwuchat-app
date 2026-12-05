"""Phase 1 desktop sends API-only chat requests without art settings."""
import unittest
from unittest.mock import patch

from uwuchat_companion.api_service import (
    API_ONLY_DISABLED_TOOLS,
    execute,
)


class ApiOnlyBoundaryTests(unittest.TestCase):
    def test_send_disables_image_tools(self):
        from uwuchat_api_client import client as client_module
        from uwuchat_companion import api_service

        with patch.object(
            api_service, "send_chat", return_value={"reply": "hi"}
        ) as chat, patch.object(
            client_module, "rpc", return_value={}
        ):
            execute("send_message", {
                "chatbot_id": 3, "text": "hello",
                "conversation_id": None, "model": None,
                "thinking_enabled": True, "reasoning_effort": "low",
            })
        _, kwargs = chat.call_args
        self.assertEqual(
            kwargs["disabled_tools"], list(API_ONLY_DISABLED_TOOLS))
        self.assertNotIn("image_settings", kwargs)

    def test_boundary_lists_both_image_tools(self):
        self.assertEqual(
            set(API_ONLY_DISABLED_TOOLS),
            {"generate_chat_image", "generate_image"})


if __name__ == "__main__":
    unittest.main()
