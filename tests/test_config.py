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
