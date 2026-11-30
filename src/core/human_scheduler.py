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
    active_hours: Dict[date, int]


class HumanSchedule:
    """Build a deterministic, cycle-scoped schedule from a stable seed."""

    def __init__(self, config):
        self.config = config
        self.seed = str(config.get("schedule_seed", "ncmp-humanized-v1"))
        self.min_active_days = max(1, int(config.get("active_days_min", 19)))
        self.max_active_days = max(self.min_active_days, int(config.get("active_days_max", 22)))
        self.hour_start = min(23, max(0, int(config.get("run_hour_start", 8))))
        self.hour_end = min(23, max(self.hour_start, int(config.get("run_hour_end", 22))))
        self.hour_step = max(1, int(config.get("run_hour_step", 2)))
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

        available_hours = list(range(self.hour_start, self.hour_end + 1, self.hour_step))
        if not available_hours:
            available_hours = [self.hour_start]

        hour_rng = self._rng(snapshot.period_key, "active-hours")
        active_hours = {day: hour_rng.choice(available_hours) for day in sorted(active_dates)}
        return CyclePlan(
            period_key=snapshot.period_key,
            start_date=snapshot.start_date,
            end_date=snapshot.end_date,
            active_dates=frozenset(active_dates),
            active_hours=active_hours,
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

        target_hour = plan.active_hours[current.date()]
        if current.hour != target_hour:
            return False, f"今天是活跃日，但计划启动时间为 {target_hour:02d}:00"

        return True, f"命中活跃日，计划启动时间 {target_hour:02d}:00"

    @staticmethod
    def format_plan(plan: CyclePlan) -> str:
        days = ", ".join(
            f"{day.isoformat()} {plan.active_hours[day]:02d}:00"
            for day in sorted(plan.active_dates)
        )
        return (
            f"周期 {plan.start_date.isoformat()} 至 {plan.end_date.isoformat()}，"
            f"活跃日 {len(plan.active_dates)} 天：{days}"
        )
