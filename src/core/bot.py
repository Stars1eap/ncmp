from typing import Dict

import requests

from ..utils.config import Config
from ..utils.logger import Logger
from .tasks.daily import DailyTask
from .tasks.extra import ExtraTask
from .partner_progress import PartnerProgress


class MusicPartnerBot:
    def __init__(
        self,
        config: Config,
        logger: Logger,
        session: requests.Session,
        progress: PartnerProgress,
    ):
        self.config = config
        self.logger = logger
        self.session = session
        self.progress = progress
        self.target_integral = int(config.get("target_integral", 350))
        self.last_integral = None
        self.api = {
            "user_info": "https://music.163.com/api/nuser/account/get",
        }

    def run(self) -> bool:
        try:
            self._verify_user()
            
            # 处理基础评分任务
            daily_task = DailyTask(self.session, self.logger, self.config)
            complete, task_data = daily_task._get_daily_tasks()
            if not complete:
                daily_task._process_tasks(task_data, stop_requested=self._target_reached)

            if self._target_reached():
                return True
            
            # 处理额外评分任务
            extra_task = ExtraTask(self.session, self.logger, self.config)
            extra_task.process_extra_tasks(
                task_data["id"],
                stop_requested=self._target_reached,
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"执行失败: {str(e)}")
            return False

    def _target_reached(self) -> bool:
        snapshot = self.progress.get_snapshot()
        self.last_integral = snapshot.total_integral
        self.logger.info(
            f"本期积分 {snapshot.total_integral}/{self.target_integral} "
            f"(第 {snapshot.week or '-'} 周)"
        )
        return snapshot.total_integral >= self.target_integral

    def _verify_user(self) -> None:
        """验证用户信息"""
        try:
            self.logger.info("开始验证用户信息...")
            response = self.session.get(
                url=self.api["user_info"],
                timeout=float(self.config.get("request_timeout", 20)),
            ).json()
            
            profile = response.get("profile")
            if profile:
                self.logger.info(f'用户名: {profile["nickname"]}')
            else:
                raise RuntimeError("获取用户信息失败")
                
        except Exception as e:
            raise RuntimeError(f"验证用户信息失败: {str(e)}")
