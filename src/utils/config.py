import json
import os
import random
from typing import Any, Dict, Optional


class Config:
    def __init__(self):
        self.config_data: Dict = self._load_config()
    
    def _load_config(self) -> Dict:
        if self._check_env_variables():
            return self._load_from_env()
        return self._load_from_file()
    
    def _check_env_variables(self) -> bool:
        required_vars = ["MUSIC_U", "CSRF"]
        return all(os.getenv(var) for var in required_vars)
    
    def _load_from_env(self) -> Dict:
        config = {}
        
        # 必需的环境变量
        config["Cookie_MUSIC_U"] = os.getenv("MUSIC_U")
        config["Cookie___csrf"] = os.getenv("CSRF")
        
        # 可选的环境变量
        if notify_email := os.getenv("NOTIFY_EMAIL"):
            config["notify_email"] = notify_email
        if email_password := os.getenv("EMAIL_PASSWORD"):
            config["email_password"] = email_password
        if smtp_server := os.getenv("SMTP_SERVER"):
            config["smtp_server"] = smtp_server
        if smtp_port := os.getenv("SMTP_PORT"):
            config["smtp_port"] = int(smtp_port)
        if wait_min := os.getenv("WAIT_TIME_MIN"):
            config["wait_time_min"] = float(wait_min)
        if wait_max := os.getenv("WAIT_TIME_MAX"):
            config["wait_time_max"] = float(wait_max)
        if score := os.getenv("SCORE"):
            config["score"] = int(score)
            config["legacy_score_mode"] = True
        if full_extra_tasks := os.getenv("FULL_EXTRA_TASKS"):
            config["full_extra_tasks"] = full_extra_tasks.lower() in ("1", "true", "yes")

        if target_integral := os.getenv("TARGET_INTEGRAL"):
            config["target_integral"] = int(target_integral)
        if schedule_seed := os.getenv("NCMP_SCHEDULE_SEED"):
            config["schedule_seed"] = schedule_seed
        if expected_daily_integral := os.getenv("EXPECTED_DAILY_INTEGRAL"):
            config["expected_daily_integral"] = int(expected_daily_integral)
        if active_days_buffer_max := os.getenv("ACTIVE_DAYS_BUFFER_MAX"):
            config["active_days_buffer_max"] = int(active_days_buffer_max)
        if run_window_start_hour := os.getenv("RUN_WINDOW_START_HOUR"):
            config["run_window_start_hour"] = int(run_window_start_hour)
        if run_window_end_hour := os.getenv("RUN_WINDOW_END_HOUR"):
            config["run_window_end_hour"] = int(run_window_end_hour)
        if schedule_latest_start_hour := os.getenv("SCHEDULE_LATEST_START_HOUR"):
            config["schedule_latest_start_hour"] = int(schedule_latest_start_hour)
        if request_timeout := os.getenv("REQUEST_TIMEOUT"):
            config["request_timeout"] = float(request_timeout)
        if score_choices := os.getenv("SCORE_CHOICES"):
            config["score_choices"] = self._parse_score_choices(score_choices)
            config["legacy_score_mode"] = False
        if extra_score_choices := os.getenv("EXTRA_SCORE_CHOICES"):
            config["extra_score_choices"] = self._parse_score_choices(extra_score_choices)
        if randomize_work_order := os.getenv("RANDOMIZE_WORK_ORDER"):
            config["randomize_work_order"] = randomize_work_order.lower() in ("1", "true", "yes")
            
        # 自动登录相关配置
        if phone := os.getenv("NETEASE_PHONE"):
            config["netease_phone"] = phone
        if password := os.getenv("NETEASE_PASSWORD"):
            config["netease_password"] = password
        if md5_password := os.getenv("NETEASE_MD5_PASSWORD"):
            config["netease_md5_password"] = md5_password
            
        # GitHub相关配置
        if gh_token := os.getenv("GH_TOKEN"):
            config["gh_token"] = gh_token
        if gh_repo := os.getenv("GH_REPO"):
            config["gh_repo"] = gh_repo
            
        config.setdefault("wait_time_min", 15)
        config.setdefault("wait_time_max", 20)
        config.setdefault("score", 3)  # 默认使用3-4分策略
        config.setdefault("target_integral", 340)
        if not config.get("legacy_score_mode"):
            config.setdefault("score_choices", [3, 4])
        config.setdefault("extra_score_choices", [2, 3, 4])
        config.setdefault("randomize_work_order", True)
        
        return config
    
    def _load_from_file(self) -> Dict:
        try:
            config_path = "config/setting.json"
            if not os.path.exists(config_path):
                raise FileNotFoundError(f"配置文件 {config_path} 不存在")
                
            with open(config_path, "r", encoding="utf-8") as file:
                config = json.loads(file.read())
                
            self._validate_config(config)
            return config
            
        except Exception as e:
            raise RuntimeError(f"配置加载失败: {str(e)}")
            
    def _validate_config(self, config: Dict) -> None:
        required_keys = ["Cookie_MUSIC_U", "Cookie___csrf"]
        for key in required_keys:
            if not config.get(key):
                raise ValueError(f"配置文件中缺少必要的配置项: {key}")
        
        # 设置默认值
        config.setdefault("wait_time_min", 15)
        config.setdefault("wait_time_max", 20)
        config.setdefault("smtp_server", "smtp.gmail.com")
        config.setdefault("smtp_port", 465)
        config.setdefault("score", 3)
        config.setdefault("full_extra_tasks", False)
        config.setdefault("target_integral", 340)
        config.setdefault("schedule_seed", "ncmp-humanized-v1")
        config.setdefault("expected_daily_integral", 23)
        config.setdefault("active_days_buffer_max", 3)
        config.setdefault("active_day_gap_min", 1)
        config.setdefault("active_day_gap_max", 4)
        config.setdefault("run_window_start_hour", 8)
        config.setdefault("run_window_end_hour", 9)
        config.setdefault("schedule_latest_start_hour", 14)
        config.setdefault("schedule_timezone", "Asia/Shanghai")
        if not config.get("legacy_score_mode"):
            config.setdefault("score_choices", [3, 4])
        config.setdefault("extra_score_choices", [2, 3, 4])
        config.setdefault("randomize_work_order", True)
        config.setdefault("request_timeout", 20)

    @staticmethod
    def _parse_score_choices(value: str):
        choices = []
        for item in value.split(","):
            item = item.strip()
            if item.isdigit() and 1 <= int(item) <= 5:
                choices.append(int(item))
        return choices or [3, 4]

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项"""
        return self.config_data.get(key, default)

    def get_wait_time(self) -> float:
        """获取随机等待时间"""
        min_time = float(self.get("wait_time_min", 15))
        max_time = float(self.get("wait_time_max", 20))
        if min_time < 0 or max_time < 0:
            raise ValueError("等待时间不能为负数")
        if min_time > max_time:
            raise ValueError("wait_time_min 不能大于 wait_time_max")
        return random.uniform(min_time, max_time)
