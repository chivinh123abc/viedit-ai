import os
import unittest
from unittest.mock import patch

from src.config import ROOT, load_settings


@patch.dict(os.environ, {}, clear=True)
class ConfigTests(unittest.TestCase):
    def test_example_is_local(self):
        config = load_settings(ROOT / ".env.example")
        self.assertEqual(config.app_mode, "mock")
        self.assertFalse(config.allow_external)
        self.assertEqual(config.max_requests, 0)
        self.assertEqual(config.provider_api_key, "")
        self.assertEqual(config.cache_dir, ROOT / ".cache")

    def test_environment_override_and_secret(self):
        os.environ.update(MAX_WORKERS="2", PROVIDER_API_KEY="test-only-key")
        config = load_settings(ROOT / ".env.example")
        self.assertEqual(config.max_workers, 2)
        self.assertEqual(config.provider_api_key, "test-only-key")
        self.assertNotIn("test-only-key", repr(config))

    def test_invalid_limit(self):
        os.environ["MAX_REQUESTS"] = "-1"
        with self.assertRaises(ValueError):
            load_settings(ROOT / ".env.example")

    def test_missing_key_stops_before_call(self):
        from unittest.mock import Mock

        os.environ.update(APP_MODE="real", ALLOW_EXTERNAL="true", MAX_REQUESTS="1", MODEL_ID="demo")
        request = Mock()
        settings = load_settings(ROOT / ".env.example")
        with self.assertRaisesRegex(ValueError, "PROVIDER_API_KEY"):
            settings.require_provider(source_allows_external=True, requests_used=0)
            request()
        request.assert_not_called()

    def test_provider_permission_and_quota(self):
        os.environ.update(MODEL_ID="demo", PROVIDER_API_KEY="test-only-secret", MAX_REQUESTS="2")
        settings = load_settings(ROOT / ".env.example")
        with self.assertRaises(PermissionError):
            settings.require_provider(source_allows_external=True, requests_used=0)
        os.environ.update(APP_MODE="real")
        with self.assertRaises(PermissionError):
            load_settings(ROOT / ".env.example").require_provider(source_allows_external=True, requests_used=0)
        os.environ.update(ALLOW_EXTERNAL="true")
        settings = load_settings(ROOT / ".env.example")
        settings.require_provider(source_allows_external=True, requests_used=1)
        self.assertNotIn("test-only-secret", str(settings.summary()))
        for allowed, used in [(False, 0), ("false", 0), (True, 2), (True, -1), (True, True)]:
            with self.subTest(allowed=allowed, used=used), self.assertRaises(PermissionError):
                settings.require_provider(source_allows_external=allowed, requests_used=used)

    def test_no_invalid_values_in_errors(self):
        for name in ("MAX_REQUESTS", "MAX_UPLOAD_MB", "MAX_WORKERS", "ALLOW_EXTERNAL"):
            with patch.dict(os.environ, {name: "test-only-secret"}):
                with self.assertRaises(ValueError) as err:
                    load_settings(ROOT / ".env.example")
                self.assertNotIn("test-only-secret", str(err.exception))
