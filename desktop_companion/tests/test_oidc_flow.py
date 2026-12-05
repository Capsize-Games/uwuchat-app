"""Check native OIDC audience separation for ID and API tokens."""

import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from uwuchat_companion.oidc_flow import (
    AUDIENCE, CLIENT_ID, _verify_identity,
)


class OidcIdentityAudienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def _token(self, audience: str) -> str:
        return jwt.encode({
            "iss": "https://issuer.example", "aud": audience, "sub": "owner",
            "nonce": "expected", "exp": 4_102_444_800,
        }, self.private_key, algorithm="RS256", headers={"kid": "test-key"})

    @patch("uwuchat_companion.oidc_flow._signing_key")
    def test_client_id_audience_is_accepted(self, signing_key):
        signing_key.return_value = self.private_key.public_key()
        claims = _verify_identity({"issuer": "https://issuer.example"},
                                  self._token(CLIENT_ID), "expected")
        self.assertEqual(claims["sub"], "owner")

    @patch("uwuchat_companion.oidc_flow._signing_key")
    def test_resource_audience_is_rejected_for_id_token(self, signing_key):
        signing_key.return_value = self.private_key.public_key()
        with self.assertRaises(jwt.InvalidAudienceError):
            _verify_identity({"issuer": "https://issuer.example"},
                              self._token(AUDIENCE), "expected")


if __name__ == "__main__":
    unittest.main()
