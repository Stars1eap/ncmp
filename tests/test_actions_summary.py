import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import main
from src.core.partner_progress import PartnerSnapshot


class AutoScoreActionsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.summary = Path(self.directory.name) / "summary.md"
        self.output = Path(self.directory.name) / "output"
        self.output.touch()
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {
            "MUSIC_U": "test-cookie",
            "CSRF": "test-csrf",
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "GITHUB_OUTPUT": str(self.output),
            "GITHUB_EVENT_NAME": "schedule",
            "NCMP_SCHEDULE_CRON": "7 17 * * *",
        }, clear=True).start()
        patch("main.CookieValidator.validate", return_value=(True, "OK")).start()
        self.snapshot = patch("main.PartnerProgress.get_snapshot").start()
        self.run_bot = patch("main.MusicPartnerBot.run", return_value=True).start()
        today = date(2026, 12, 9)
        self.set_integral(100, today)
        self.now = datetime(2026, 12, 9, 16, tzinfo=timezone(timedelta(hours=8)))
        clock = patch("main.datetime").start()
        clock.now.side_effect = lambda tz: self.now.astimezone(tz)

    def set_integral(self, total, day):
        self.snapshot.return_value = PartnerSnapshot("75", 1, day, day, total, total)

    def test_scheduled_active_day_runs_at_first_beijing_check(self):
        self.now = datetime(2026, 12, 8, 17, 7, tzinfo=timezone.utc)
        os.environ["NCMP_CHECKED_DAY"] = "2026-12-09"
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_called_once_with()
        summary = self.summary.read_text(encoding="utf-8")
        self.assertIn("执行成功", summary)
        self.assertIn("命中活跃日", summary)
        self.assertIn("2026-12-09", summary)
        self.assertIn("7 17 * * *", summary)

    def test_only_successful_execution_marks_completion(self):
        self.run_bot.side_effect = [False, True]
        self.assertEqual(main.main(), 1)
        self.assertEqual(self.output.read_text(), "")
        self.assertEqual(main.main(), 0)
        self.assertEqual(self.output.read_text().strip(), "scored=true")

    def test_midnight_between_check_and_run_does_not_use_stale_day(self):
        os.environ["NCMP_CHECKED_DAY"] = "2026-12-08"
        self.assertEqual(main.main(), 1)
        self.run_bot.assert_not_called()
        self.assertEqual(self.output.read_text(), "")

    def test_delayed_scheduled_active_day_has_no_afternoon_cutoff(self):
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_called_once_with()
        self.assertIn("命中活跃日", self.summary.read_text(encoding="utf-8"))

    def test_scheduled_run_skips_expired_cycle(self):
        self.now += timedelta(days=1)
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_not_called()
        self.assertEqual(self.output.read_text(), "")
        self.assertIn("不在本期周期内", self.summary.read_text(encoding="utf-8"))

    def test_target_skip_is_reported_even_for_forced_manual_run(self):
        os.environ["NCMP_FORCE_RUN"] = "true"
        self.set_integral(340, date(2026, 12, 9))
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_not_called()
        summary = self.summary.read_text(encoding="utf-8") if self.summary.exists() else ""
        self.assertIn("跳过", summary)
        self.assertIn("已达到目标积分", summary)
        self.assertEqual(self.output.read_text(), "")

    def test_forced_manual_run_reports_success_outside_the_window(self):
        os.environ["NCMP_FORCE_RUN"] = "true"
        os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
        os.environ["NCMP_SCHEDULE_CRON"] = ""
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_called_once_with()
        summary = self.summary.read_text(encoding="utf-8") if self.summary.exists() else ""
        self.assertIn("执行成功", summary)
        self.assertIn("手动强制执行", summary)
        self.assertNotIn("test-cookie", summary)


if __name__ == "__main__":
    unittest.main()
