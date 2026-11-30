from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional

import requests

from ..utils.logger import Logger
from .weapi import WeapiEncoder


@dataclass(frozen=True)
class PartnerSnapshot:
    period_key: str
    week: Optional[int]
    start_date: date
    end_date: date
    total_integral: int
    current_week_integral: int


class PartnerProgress:
    API_URL = "https://interface.music.163.com/weapi/music/partner/home/get"
    CHINA_TIMEZONE = timezone(timedelta(hours=8))

    def __init__(
        self,
        session: requests.Session,
        logger: Logger,
        request_timeout: float = 20,
    ):
        self.session = session
        self.logger = logger
        self.request_timeout = request_timeout
        self.encoder = WeapiEncoder()

    def get_snapshot(self) -> PartnerSnapshot:
        csrf = str(self.session.cookies.get("__csrf", ""))
        if not csrf:
            raise RuntimeError("缺少 __csrf Cookie，无法读取本期积分")

        payload = self.encoder.encode({"csrf_token": csrf})
        response = self.session.post(
            self.API_URL,
            params={"csrf_token": csrf},
            data=payload,
            headers={"Referer": "https://mp.music.163.com/"},
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        body = response.json()

        if body.get("code") != 200:
            message = body.get("message") or body.get("msg") or "未知错误"
            raise RuntimeError(f"读取本期积分失败: {message} (code={body.get('code')})")

        data = body.get("data") or {}
        integral = data.get("integral") or {}
        if not isinstance(integral, dict) or "integral" not in integral:
            raise RuntimeError("本期积分响应格式异常")

        total = self._as_int(integral.get("integral"))
        current_week = self._as_int(integral.get("currentWeekIntegral"))
        start_date = self._timestamp_to_date(data.get("startDate"))
        end_date = self._timestamp_to_date(data.get("endDate"))

        if start_date is None or end_date is None:
            raise RuntimeError("平台响应缺少本期起止日期")

        period_key = str(data.get("period") or f"{start_date.isoformat()}:{end_date.isoformat()}")
        week = data.get("week")
        return PartnerSnapshot(
            period_key=period_key,
            week=int(week) if week is not None else None,
            start_date=start_date,
            end_date=end_date,
            total_integral=total,
            current_week_integral=current_week,
        )

    @classmethod
    def _timestamp_to_date(cls, value: Any) -> Optional[date]:
        if value in (None, ""):
            return None
        try:
            timestamp = float(value)
        except (TypeError, ValueError):
            return None
        if timestamp > 10_000_000_000:
            timestamp /= 1000
        return datetime.fromtimestamp(timestamp, tz=cls.CHINA_TIMEZONE).date()

    @staticmethod
    def _as_int(value: Any) -> int:
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0
