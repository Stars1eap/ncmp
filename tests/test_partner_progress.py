import unittest
from datetime import date

from src.core.partner_progress import PartnerProgress


class FakeCookies:
    def get(self, key, default=None):
        return "csrf-value" if key == "__csrf" else default


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


class FakeSession:
    def __init__(self, body):
        self.cookies = FakeCookies()
        self.body = body
        self.post_kwargs = None

    def post(self, url, **kwargs):
        self.post_kwargs = kwargs
        return FakeResponse(self.body)


class FakeLogger:
    def info(self, message):
        pass


class PartnerProgressTests(unittest.TestCase):
    def test_reads_platform_total_and_period_dates(self):
        session = FakeSession(
            {
                "code": 200,
                "data": {
                    "period": 74,
                    "week": 2,
                    "startDate": 1794153600000,
                    "endDate": 1796572799000,
                    "integral": {
                        "integral": 349,
                        "currentWeekIntegral": 86,
                    },
                },
            }
        )

        result = PartnerProgress(session, FakeLogger()).get_snapshot()

        self.assertEqual(result.period_key, "74")
        self.assertEqual(result.week, 2)
        self.assertEqual(result.total_integral, 349)
        self.assertEqual(result.current_week_integral, 86)
        self.assertEqual(result.start_date, date(2026, 11, 9))
        self.assertEqual(result.end_date, date(2026, 12, 6))
        self.assertIn("params", session.post_kwargs["data"])
        self.assertIn("encSecKey", session.post_kwargs["data"])

    def test_rejects_api_error(self):
        session = FakeSession({"code": 301, "message": "需要登录"})
        with self.assertRaisesRegex(RuntimeError, "需要登录"):
            PartnerProgress(session, FakeLogger()).get_snapshot()


if __name__ == "__main__":
    unittest.main()
