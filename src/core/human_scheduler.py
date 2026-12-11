import hashlib
import math
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Dict, FrozenSet, Optional, Tuple
from zoneinfo import ZoneInfo

from .partner_progress import PartnerSnapshot


@dataclass(frozen=True)
class CyclePlan:
    period_key: str
    start_date: date
    end_date: date
    active_dates: FrozenSet[date]
    active_minutes: Dict[date, int]


class HumanSchedule:
    """Build a deterministic, cycle-scoped schedule from a stable seed."""

    def __init__(self, config):
        self.config = config
        self.seed = str(config.get("schedule_seed", "ncmp-humanized-v1"))
        self.target_integral = max(1, int(config.get("target_integral", 340)))
        self.expected_daily_integral = max(
            1,
            int(config.get("expected_daily_integral", 23)),
        )
        self.active_days_buffer_max = max(
            0,
            int(config.get("active_days_buffer_max", 3)),
        )
        self.active_day_gap_min = max(1, int(config.get("active_day_gap_min", 1)))
        self.active_day_gap_max = max(
            self.active_day_gap_min,
            int(config.get("active_day_gap_max", 4)),
        )
        self.window_start_hour = min(23, max(0, int(config.get("run_window_start_hour", 8))))
        self.window_end_hour = min(
            23,
            max(self.window_start_hour, int(config.get("run_window_end_hour", 9))),
        )
        self.latest_start_hour = min(
            23,
            max(self.window_end_hour, int(config.get("schedule_latest_start_hour", 14))),
        )
        self.timezone = self._load_timezone(str(config.get("schedule_timezone", "Asia/Shanghai")))

    @staticmethod
    def _load_timezone(name: str):
        try:
            return ZoneInfo(name)
        except Exception:
            return timezone(timedelta(hours=8))

    def _rng(self, period_key: str, purpose: str) -> random.Random:
        digest = hashlib.sha256(f"{self.seed}:{period_key}:{purpose}".encode("utf-8")).digest()
        return random.Random(int.from_bytes(digest, "big"))

    def build_plan(self, snapshot: PartnerSnapshot) -> CyclePlan:
        total_days = (snapshot.end_date - snapshot.start_date).days + 1
        if total_days <= 0:
            raise ValueError("周期结束日期必须晚于开始日期")

        rng = self._rng(snapshot.period_key, "active-days")
        required_days = math.ceil(self.target_integral / self.expected_daily_integral)
        possible_buffer = max(0, min(self.active_days_buffer_max, total_days - required_days))
        active_count = min(total_days, required_days + rng.randint(0, possible_buffer))
        active_dates = self._build_irregular_dates(
            snapshot.start_date,
            total_days,
            active_count,
            rng,
        )

        start_minute = self.window_start_hour * 60
        end_minute = self.window_end_hour * 60
        time_rng = self._rng(snapshot.period_key, "active-times")
        active_minutes = {
            day: time_rng.randint(start_minute, end_minute)
            for day in sorted(active_dates)
        }
        return CyclePlan(
            period_key=snapshot.period_key,
            start_date=snapshot.start_date,
            end_date=snapshot.end_date,
            active_dates=frozenset(active_dates),
            active_minutes=active_minutes,
        )

    def _build_irregular_dates(
        self,
        start_date: date,
        total_days: int,
        active_count: int,
        rng: random.Random,
    ) -> set:
        if active_count >= total_days:
            return {
                start_date + timedelta(days=offset)
                for offset in range(total_days)
            }

        max_edge_offset = min(2, (total_days - active_count) // 2)
        start_offset = rng.randint(0, max_edge_offset)
        end_offset = rng.randint(0, max_edge_offset)
        gap_count = active_count - 1
        minimum_gap_sum = self.active_day_gap_min * gap_count
        maximum_gap_sum = min(
            self.active_day_gap_max * gap_count,
            total_days - 1 - start_offset - end_offset,
        )
        if maximum_gap_sum < minimum_gap_sum:
            raise ValueError("无法在周期内安排足够的活跃日")

        gap_sum = maximum_gap_sum
        gaps = [self.active_day_gap_min] * gap_count
        extra_gap_days = gap_sum - minimum_gap_sum
        while extra_gap_days > 0:
            candidates = [
                index
                for index, gap in enumerate(gaps)
                if gap < self.active_day_gap_max
            ]
            selected = rng.choice(candidates)
            gaps[selected] += 1
            extra_gap_days -= 1

        active_dates = {start_date + timedelta(days=start_offset)}
        current_offset = start_offset
        for gap in gaps:
            current_offset += gap
            active_dates.add(start_date + timedelta(days=current_offset))

        return active_dates

    def _planned_minute_for_date(self, plan: CyclePlan, target_date: date) -> int:
        if target_date in plan.active_minutes:
            return plan.active_minutes[target_date]
        date_rng = self._rng(
            plan.period_key,
            f"catchup-time:{target_date.isoformat()}",
        )
        return date_rng.randint(
            self.window_start_hour * 60,
            self.window_end_hour * 60,
        )

    def should_run(
        self,
        plan: CyclePlan,
        now: Optional[datetime] = None,
        force: bool = False,
        current_integral: Optional[int] = None,
        *,
        date_only: bool = False,
    ) -> Tuple[bool, str]:
        if force:
            return True, "手动强制执行"

        current = now or datetime.now(tz=self.timezone)
        if current.tzinfo is None:
            current = current.replace(tzinfo=self.timezone)
        else:
            current = current.astimezone(self.timezone)

        if date_only and not plan.start_date <= current.date() <= plan.end_date:
            return False, f"{current.date().isoformat()} 不在本期周期内"

        catchup = False
        if current.date() not in plan.active_dates:
            if current_integral is None or current_integral >= self.target_integral:
                return False, f"{current.date().isoformat()} 不是本期活跃日"

            remaining_integral = self.target_integral - current_integral
            required_days = math.ceil(remaining_integral / self.expected_daily_integral)
            remaining_days = (plan.end_date - current.date()).days + 1
            if remaining_days > required_days + 1:
                return False, f"{current.date().isoformat()} 暂不执行，保留周期末尾补跑空间"
            catchup = True

        day_type = "补跑日" if catchup else "活跃日"
        if date_only:
            return True, f"{current.date().isoformat()} 命中{day_type}，立即执行"

        target_minute = self._planned_minute_for_date(plan, current.date())
        target_hour, target_minute_of_hour = divmod(target_minute, 60)
        target_label = f"{target_hour:02d}:{target_minute_of_hour:02d}"
        current_minute = current.hour * 60 + current.minute

        if current_minute < target_minute:
            return False, f"今天是{day_type}，计划启动时间为 {target_label}，当前仍未到执行时间"

        if current.hour > self.latest_start_hour:
            return False, f"今天是活跃日，但已超过最晚补跑时间 {self.latest_start_hour:02d}:59"

        return True, f"命中{day_type}，计划启动时间为 {target_label}"

    @staticmethod
    def format_plan(plan: CyclePlan, *, date_only: bool = False) -> str:
        if date_only:
            days = ", ".join(day.isoformat() for day in sorted(plan.active_dates))
        else:
            days = ", ".join(
                f"{day.isoformat()} {plan.active_minutes[day] // 60:02d}:{plan.active_minutes[day] % 60:02d}"
                for day in sorted(plan.active_dates)
            )
        return (
            f"周期 {plan.start_date.isoformat()} 至 {plan.end_date.isoformat()}，"
            f"活跃日 {len(plan.active_dates)} 天：{days}"
        )
