"""Random character creation polling for the desktop companion."""
import unittest
from unittest.mock import patch

from uwuchat_api_client import client as uwuchat_client
from uwuchat_companion import api_creation


class CreationPollTests(unittest.TestCase):
    def test_ready_roster_returned(self):
        rosters = [
            [{"id": 9, "creation_status": "generating"}],
            [{"id": 9, "creation_status": "ready", "name": "Zed"}],
        ]
        with patch.object(uwuchat_client, "rpc",
                          return_value={"chatbot_id": 9}), \
             patch.object(uwuchat_client, "characters",
                          side_effect=rosters), \
             patch("time.sleep") as nap:
            result = api_creation._create_random({})
        self.assertEqual(result["characters"][0]["name"], "Zed")
        nap.assert_called_once()

    def test_failed_generation_raises(self):
        rows = [{"id": 9, "creation_status": "failed"}]
        with patch.object(uwuchat_client, "rpc",
                          return_value={"chatbot_id": 9}), \
             patch.object(uwuchat_client, "characters",
                          return_value=rows), \
             self.assertRaises(uwuchat_client.UwuchatError):
            api_creation._create_random({})

    def test_missing_id_raises(self):
        with patch.object(uwuchat_client, "rpc", return_value={}), \
             self.assertRaises(uwuchat_client.UwuchatError):
            api_creation._create_random({})


if __name__ == "__main__":
    unittest.main()
