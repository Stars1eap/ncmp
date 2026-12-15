from datetime import datetime, timezone
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class DailyCheckTests(unittest.TestCase):
    def setUp(self):
        from src.utils import daily_check
        self.check = daily_check
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name) / "output"
        self.summary = Path(temp.name) / "summary"
        self.env = patch.dict(os.environ, {
            "GITHUB_OUTPUT": str(self.output), "GITHUB_STEP_SUMMARY": str(self.summary),
            "GITHUB_REPOSITORY": "owner/example", "GITHUB_TOKEN": "test-token",
            "GITHUB_API_URL": "https://api.github.com", "NCMP_FORCE_RUN": "true",
        }, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.now = datetime(2026, 12, 15, 17, 7, tzinfo=timezone.utc)

    def run_check(self, artifacts):
        with patch.object(self.check, "urlopen") as fetch:
            response = fetch.return_value.__enter__.return_value
            response.read.return_value = json.dumps({"artifacts": artifacts}).encode()
            self.check.main(self.now)
            self.assertIn("/repos/owner/example/actions/artifacts?name=ncmp-score-2026-12-16",
                          fetch.call_args.args[0].full_url)
        return self.output.read_text(encoding="utf-8").splitlines()

    def test_beijing_day_and_previous_or_expired_markers(self):
        lines = self.run_check([{"name": "ncmp-score-2026-12-15", "expired": False},
                                {"name": "ncmp-score-2026-12-16", "expired": True}])
        self.assertIn("day=2026-12-16", lines)
        self.assertIn("completed=false", lines)

    def test_existing_marker_skips_even_if_forced(self):
        lines = self.run_check([{"name": "ncmp-score-2026-12-16", "expired": False}])
        self.assertIn("completed=true", lines)
        self.assertIn("跳过", self.summary.read_text(encoding="utf-8"))

    def test_api_error_never_allows_execution(self):
        with patch.object(self.check, "urlopen", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.check.main(self.now)
        self.assertFalse(self.output.exists())
