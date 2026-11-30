import unittest
from datetime import date, datetime, time, timedelta, timezone

from src.core.human_scheduler import HumanSchedule
from src.core.partner_progress import PartnerSnapshot


class FakeConfig:
    def __init__(self, **values):
        self.values = values

    def get(self, key, default=None):
        return self.values.get(key, default)


def snapshot(start: date = date(2026, 11, 9), end: date = date(2026, 12, 6), period="74"):
    return PartnerSnapshot(
        period_key=period,
        week=1,
        start_date=start,
        end_date=end,
        total_integral=120,
        current_week_integral=30,
    )


class HumanScheduleTests(unittest.TestCase):
    def setUp(self):
        self.config = FakeConfig(
            schedule_seed="research-seed",
            active_days_min=19,
            active_days_max=22,
            run_window_start_hour=8,
            run_window_end_hour=10,
            schedule_latest_start_hour=14,
            schedule_timezone="Asia/Shanghai",
        )
        self.schedule = HumanSchedule(self.config)

    def test_plan_is_deterministic_and_inside_current_period(self):
        current = snapshot()
        first = self.schedule.build_plan(current)
        second = self.schedule.build_plan(current)

        self.assertEqual(first.active_dates, second.active_dates)
        self.assertEqual(first.active_minutes, second.active_minutes)
        self.assertGreaterEqual(len(first.active_dates), 19)
        self.assertLessEqual(len(first.active_dates), 22)
        for active_date in first.active_dates:
            self.assertGreaterEqual(active_date, current.start_date)
            self.assertLessEqual(active_date, current.end_date)
            self.assertGreaterEqual(first.active_minutes[active_date], 8 * 60)
            self.assertLessEqual(first.active_minutes[active_date], 10 * 60)

    def test_different_periods_get_different_plans(self):
        first = self.schedule.build_plan(snapshot())
        second = self.schedule.build_plan(
            snapshot(
                start=date(2026, 12, 7),
                end=date(2027, 1, 3),
                period="75",
            )
        )

        self.assertNotEqual(first.active_dates, second.active_dates)

    def test_active_day_count_varies_between_periods(self):
        counts = set()
        start = date(2026, 11, 9)
        for period in range(20):
            period_start = start + timedelta(days=period * 28)
            plan = self.schedule.build_plan(
                snapshot(
                    start=period_start,
                    end=period_start + timedelta(days=27),
                    period=str(74 + period),
                )
            )
            counts.add(len(plan.active_dates))

        self.assertGreater(len(counts), 1)
        self.assertTrue(all(19 <= count <= 22 for count in counts))

    def test_should_run_only_on_active_date_and_scheduled_time(self):
        plan = self.schedule.build_plan(snapshot())
        active_date = sorted(plan.active_dates)[0]
        scheduled_minute = plan.active_minutes[active_date]
        active_time = (
            datetime.combine(active_date, time.min, tzinfo=self.schedule.timezone)
            + timedelta(minutes=scheduled_minute)
        )

        should_run, _ = self.schedule.should_run(plan, active_time)
        self.assertTrue(should_run)

        inactive_date = next(
            snapshot().start_date + timedelta(days=offset)
            for offset in range(28)
            if snapshot().start_date + timedelta(days=offset) not in plan.active_dates
        )
        inactive_time = datetime.combine(
            inactive_date,
            datetime.min.time().replace(hour=9),
            tzinfo=self.schedule.timezone,
        )
        should_run, _ = self.schedule.should_run(plan, inactive_time)
        self.assertFalse(should_run)

        early_time = active_time - timedelta(minutes=1)
        should_run, _ = self.schedule.should_run(plan, early_time)
        self.assertFalse(should_run)

        late_time = active_time.replace(hour=15, minute=0)
        should_run, _ = self.schedule.should_run(plan, late_time)
        self.assertFalse(should_run)

    def test_force_run_bypasses_schedule(self):
        plan = self.schedule.build_plan(snapshot())
        inactive_time = datetime(2026, 11, 9, 1, 0, tzinfo=self.schedule.timezone)
        should_run, _ = self.schedule.should_run(plan, inactive_time, force=True)
        self.assertTrue(should_run)


if __name__ == "__main__":
    unittest.main()
