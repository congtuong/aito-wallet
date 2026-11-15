"""The pasted credential document is SDK-valid; the guard must stop it first.

This exercises the real google-auth refresh path with a generated RSA key and
a transport spy: absent the guard, google-auth POSTs to ``token_uri``. No
network is used — the spy records the call instead of sending it.
"""

import json

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

service_account = pytest.importorskip("google.oauth2.service_account")
serialization = pytest.importorskip("cryptography.hazmat.primitives.serialization")

from courtpay_agents.agent.llm.catalog import get_provider
from courtpay_agents.agent.llm.domain import LLMConfigError
from courtpay_agents.agent.llm.security import NetworkBaseUrlGuard
from courtpay_agents.agent.llm.validation import ConfigValidator


def _service_account_info(token_uri: str) -> dict:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    return {
        "type": "service_account",
        "project_id": "p",
        "private_key_id": "kid",
        "private_key": pem,
        "client_email": "svc@p.iam.gserviceaccount.com",
        "client_id": "123",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": token_uri,
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    }


class _SpyTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def __call__(self, url, method="POST", headers=None, body=None, timeout=None):
        self.calls.append((url, method))
        raise AssertionError("outbound refresh attempted")


@pytest.mark.parametrize(
    "token_uri",
    [
        "HTTPS://169.254.169.254/token",
        "  https://169.254.169.254/token  ",
    ],
)
def test_guard_stops_the_refresh_before_google_auth(token_uri):
    info = _service_account_info(token_uri)

    with pytest.raises(LLMConfigError):
        ConfigValidator(NetworkBaseUrlGuard(allowed_hosts=[])).validate(
            get_provider("vertex_ai"),
            {
                "model": "gemini-3.8-flash",
                "vertex_project": "p",
                "vertex_location": "us-central1",
                "vertex_credentials": json.dumps(info),
            },
        )

    # The same document is SDK-valid: a refresh would POST to the private host.
    credentials = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    spy = _SpyTransport()
    with pytest.raises(AssertionError):
        credentials.refresh(spy)
    assert spy.calls == [(token_uri, "POST")]
