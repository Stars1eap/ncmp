import hashlib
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
        self.min_active_days = max(1, int(config.get("active_days_min", 19)))
        self.max_active_days = max(self.min_active_days, int(config.get("active_days_max", 22)))
        self.window_start_hour = min(23, max(0, int(config.get("run_window_start_hour", 8))))
        self.window_end_hour = min(
            23,
            max(self.window_start_hour, int(config.get("run_window_end_hour", 10))),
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
        upper_bound = min(self.max_active_days, total_days)
        lower_bound = min(self.min_active_days, upper_bound)
        active_count = rng.randint(lower_bound, upper_bound)

        all_dates = [
            snapshot.start_date + timedelta(days=offset)
            for offset in range(total_days)
        ]
        active_dates = set(rng.sample(all_dates, active_count))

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

    def should_run(
        self,
        plan: CyclePlan,
        now: Optional[datetime] = None,
        force: bool = False,
    ) -> Tuple[bool, str]:
        if force:
            return True, "手动强制执行"

        current = now or datetime.now(tz=self.timezone)
        if current.tzinfo is None:
            current = current.replace(tzinfo=self.timezone)
        else:
            current = current.astimezone(self.timezone)

        if current.date() not in plan.active_dates:
            return False, f"{current.date().isoformat()} 不是本期活跃日"

        target_minute = plan.active_minutes[current.date()]
        target_hour, target_minute_of_hour = divmod(target_minute, 60)
        target_label = f"{target_hour:02d}:{target_minute_of_hour:02d}"
        current_minute = current.hour * 60 + current.minute

        if current_minute < target_minute:
            return False, f"今天是活跃日，计划启动时间为 {target_label}，当前仍未到执行时间"

        if current.hour > self.latest_start_hour:
            return False, f"今天是活跃日，但已超过最晚补跑时间 {self.latest_start_hour:02d}:59"

        return True, f"命中活跃日，计划启动时间为 {target_label}"

    @staticmethod
    def format_plan(plan: CyclePlan) -> str:
        days = ", ".join(
            f"{day.isoformat()} {plan.active_minutes[day] // 60:02d}:{plan.active_minutes[day] % 60:02d}"
            for day in sorted(plan.active_dates)
        )
        return (
            f"周期 {plan.start_date.isoformat()} 至 {plan.end_date.isoformat()}，"
            f"活跃日 {len(plan.active_dates)} 天：{days}"
        )
