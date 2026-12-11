import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import main
from src.core.human_scheduler import HumanSchedule
from src.core.partner_progress import PartnerSnapshot


class AutoScoreActionsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.summary = Path(self.directory.name) / "summary.md"
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {
            "MUSIC_U": "test-cookie",
            "CSRF": "test-csrf",
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "GITHUB_EVENT_NAME": "schedule",
            "NCMP_SCHEDULE_CRON": "23 6 * * *",
        }, clear=True).start()
        patch("main.CookieValidator.validate", return_value=(True, "OK")).start()
        self.snapshot = patch("main.PartnerProgress.get_snapshot").start()
        self.run_bot = patch("main.MusicPartnerBot.run", return_value=True).start()
        today = date(2026, 12, 9)
        self.set_integral(100, today)
        self.now = datetime(2026, 12, 9, 16, tzinfo=timezone(timedelta(hours=8)))
        should_run = HumanSchedule.should_run

        def at_fixed_time(scheduler, plan, **kwargs):
            return should_run(scheduler, plan, now=self.now, **kwargs)

        patch.object(HumanSchedule, "should_run", at_fixed_time).start()

    def set_integral(self, total, day):
        self.snapshot.return_value = PartnerSnapshot("75", 1, day, day, total, total)

    def test_late_schedule_summary_explains_successful_skip(self):
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_not_called()
        summary = self.summary.read_text(encoding="utf-8") if self.summary.exists() else ""
        self.assertIn("跳过", summary)
        self.assertIn("超过最晚补跑时间 14:59", summary)
        self.assertIn("23 6 * * *", summary)

    def test_afternoon_fallback_can_run_on_active_day(self):
        self.now = self.now.replace(hour=14, minute=23)
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_called_once_with()
        summary = self.summary.read_text(encoding="utf-8")
        self.assertIn("执行成功", summary)
        self.assertIn("命中活跃日", summary)

    def test_target_skip_is_reported_even_for_forced_manual_run(self):
        os.environ["NCMP_FORCE_RUN"] = "true"
        self.set_integral(340, date(2026, 12, 9))
        self.assertEqual(main.main(), 0)
        self.run_bot.assert_not_called()
        summary = self.summary.read_text(encoding="utf-8") if self.summary.exists() else ""
        self.assertIn("跳过", summary)
        self.assertIn("已达到目标积分", summary)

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
