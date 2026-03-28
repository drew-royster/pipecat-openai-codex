import base64
import json
import tempfile
import unittest
from pathlib import Path

from pipecat_openai_codex.auth import CodexAuthError, CodexAuthStore


def make_jwt(*, exp: int, client_id: str = "app_test") -> str:
    header = base64.urlsafe_b64encode(json.dumps({"alg": "none"}).encode()).decode().rstrip("=")
    payload = base64.urlsafe_b64encode(
        json.dumps({"exp": exp, "client_id": client_id}).encode()
    ).decode().rstrip("=")
    return f"{header}.{payload}.signature"


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeHTTPClient:
    def __init__(self, payload, calls):
        self._payload = payload
        self._calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, exc_tb):
        return False

    async def post(self, url, json):
        self._calls.append({"url": url, "json": json})
        return FakeResponse(self._payload)


class CodexAuthStoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_loads_valid_access_token_without_refresh(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            auth_path = Path(temp_dir) / "auth.json"
            token = make_jwt(exp=4_102_444_800)
            auth_path.write_text(
                json.dumps(
                    {
                        "OPENAI_API_KEY": "ignored",
                        "last_refresh": "2026-03-28T00:00:00Z",
                        "tokens": {
                            "access_token": token,
                            "refresh_token": "refresh-token",
                            "account_id": "account_123",
                        },
                    }
                ),
                encoding="utf-8",
            )

            store = CodexAuthStore(auth_file=auth_path)

            self.assertEqual(await store.get_access_token(), token)

    async def test_refreshes_expired_token_and_writes_updated_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            auth_path = Path(temp_dir) / "auth.json"
            expired_token = make_jwt(exp=1_600_000_000, client_id="app_refresh")
            refreshed_token = make_jwt(exp=4_102_444_800, client_id="app_refresh")
            auth_path.write_text(
                json.dumps(
                    {
                        "OPENAI_API_KEY": "ignored",
                        "last_refresh": "2026-03-28T00:00:00Z",
                        "tokens": {
                            "access_token": expired_token,
                            "refresh_token": "refresh-before",
                            "id_token": "id-before",
                            "account_id": "account_123",
                        },
                    }
                ),
                encoding="utf-8",
            )

            calls = []
            store = CodexAuthStore(
                auth_file=auth_path,
                http_client_factory=lambda: FakeHTTPClient(
                    {
                        "access_token": refreshed_token,
                        "refresh_token": "refresh-after",
                        "id_token": "id-after",
                    },
                    calls,
                ),
            )

            self.assertEqual(await store.get_access_token(), refreshed_token)
            written = json.loads(auth_path.read_text(encoding="utf-8"))
            self.assertEqual(written["tokens"]["access_token"], refreshed_token)
            self.assertEqual(written["tokens"]["refresh_token"], "refresh-after")
            self.assertEqual(written["tokens"]["id_token"], "id-after")
            self.assertEqual(calls[0]["json"]["client_id"], "app_refresh")

    async def test_malformed_auth_file_raises_relogin_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            auth_path = Path(temp_dir) / "auth.json"
            auth_path.write_text(json.dumps({"tokens": {"refresh_token": "missing-access"}}))
            store = CodexAuthStore(auth_file=auth_path)

            with self.assertRaisesRegex(CodexAuthError, r"Run `codex` and sign in again\."):
                await store.get_access_token()


if __name__ == "__main__":
    unittest.main()
