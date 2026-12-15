import unittest
from unittest.mock import Mock, patch

from src.core.tasks.extra import ExtraTask


class ExtraTaskCompletionTests(unittest.TestCase):
    def test_failed_extra_tasks_must_not_mark_the_day_complete(self):
        extra = ExtraTask(None, Mock(), {})
        tasks = [{"work": {"name": "example"}}]
        with patch.object(extra, "_get_extra_tasks", return_value=(tasks, 6)), \
             patch.object(extra, "_process_single_task", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                extra.process_extra_tasks("test")

    def test_replacement_task_can_fill_the_remaining_quota(self):
        extra = ExtraTask(None, Mock(), {"randomize_work_order": False})
        tasks = [{"work": {"name": name}} for name in ("first", "second")]
        with patch.object(extra, "_get_extra_tasks", return_value=(tasks, 6)), \
             patch.object(extra, "_process_single_task", side_effect=[RuntimeError("offline"), None]):
            extra.process_extra_tasks("test")
