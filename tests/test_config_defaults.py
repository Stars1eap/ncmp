import os
import unittest
from unittest.mock import patch

from src.core.signer import Signer
from src.utils.config import Config


class ConfigDefaultsTests(unittest.TestCase):
    def test_defaults_to_350_and_random_score_choices(self):
        with patch.dict(
            os.environ,
            {"MUSIC_U": "cookie", "CSRF": "csrf"},
            clear=True,
        ):
            config = Config()

        self.assertEqual(config.get("target_integral"), 350)
        self.assertEqual(config.get("score_choices"), [3, 4])
        self.assertFalse(config.get("legacy_score_mode", False))

    def test_legacy_score_setting_keeps_existing_behavior(self):
        with patch.dict(
            os.environ,
            {"MUSIC_U": "cookie", "CSRF": "csrf", "SCORE": "2"},
            clear=True,
        ):
            config = Config()

        self.assertTrue(config.get("legacy_score_mode"))
        self.assertIsNone(config.get("score_choices"))

    def test_explicit_score_choices_override_legacy_setting(self):
        with patch.dict(
            os.environ,
            {
                "MUSIC_U": "cookie",
                "CSRF": "csrf",
                "SCORE": "2",
                "SCORE_CHOICES": "4,5",
            },
            clear=True,
        ):
            config = Config()

        self.assertFalse(config.get("legacy_score_mode"))
        self.assertEqual(config.get("score_choices"), [4, 5])


class FakeLogger:
    def __init__(self):
        self.messages = []

    def info(self, message):
        self.messages.append(message)


class FakeConfig:
    def __init__(self, values):
        self.values = values

    def get(self, key, default=None):
        return self.values.get(key, default)


class SignerChoiceTests(unittest.TestCase):
    def test_base_and_extra_scores_use_configured_choices(self):
        config = FakeConfig(
            {
                "score_choices": [4, 5],
                "extra_score_choices": [2, 3],
            }
        )
        signer = Signer(None, "task", FakeLogger(), config)
        work = {"name": "测试歌曲", "authorName": "测试歌手"}

        for _ in range(20):
            base_score, base_tag = signer._get_score_and_tag(work)
            extra_score, extra_tag = signer._get_score_and_tag(work, is_extra=True)
            self.assertIn(base_score, {"4", "5"})
            self.assertIn(extra_score, {"2", "3"})
            self.assertEqual(base_tag, f"{base_score}-A-1")
            self.assertEqual(extra_tag, f"{extra_score}-A-1")


if __name__ == "__main__":
    unittest.main()
