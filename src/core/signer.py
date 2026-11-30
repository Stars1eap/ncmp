import random
import re
import time
from typing import Tuple

import requests

from ..utils.config import Config
from ..utils.logger import Logger
from .weapi import WeapiEncoder


class Signer:
    def __init__(self, session: requests.Session, task_id: str, logger: Logger, config: Config):
        self.session = session
        self.task_id = task_id
        self.logger = logger
        self.config = config
        self.sign_url = "https://interface.music.163.com/weapi/music/partner/work/evaluate"
        self.encoder = WeapiEncoder()
        
        self.name_pattern = re.compile('.*[a-zA-Z].*')

    def _generate_random_string(self, length: int) -> str:
        """生成指定长度的随机字符串"""
        return WeapiEncoder._generate_random_string(length)

    def _add_to_16(self, text: str) -> bytes:
        """将字符串补充到16的倍数"""
        return self.encoder._pad(text)

    def _aes_encrypt(self, text: str, key: str) -> str:
        """AES加密"""
        return self.encoder._aes_encrypt(text, key)

    def _get_params(self, data: dict) -> str:
        """获取加密后的参数"""
        return self.encoder._encrypt_params(data)

    def _get_enc_sec_key(self) -> str:
        """获取加密密钥"""
        return self.encoder._encrypt_sec_key()

    def _get_score_and_tag(self, work: dict, is_extra: bool = False) -> Tuple[str, str]:
        """根据作品信息获取评分和标签"""
        choice_key = "extra_score_choices" if is_extra else "score_choices"
        configured_choices = self.config.get(choice_key)
        if configured_choices:
            choices = [
                int(score)
                for score in configured_choices
                if str(score).isdigit() and 1 <= int(score) <= 5
            ]
            if choices:
                score = str(random.choice(choices))
                return score, f"{score}-A-1"

        # 获取评分策略，默认为4（3-4分）
        score_strategy = int(self.config.get("score", 3))
        
        # 检查名称中是否包含英文
        has_english = bool(self.name_pattern.match(work["name"] + work["authorName"]))
        
        # 根据策略和名称决定评分
        if score_strategy == 1:  # 1-2分策略
            score = "2" if has_english else "1"
        elif score_strategy == 2:  # 2-3分策略
            score = "3" if has_english else "2"
        elif score_strategy == 3:  # 3-4分策略（默认）
            score = "4" if has_english else "3"
        else:  # 固定4分
            score = "4"
            
        return score, f"{score}-A-1"

    def sign(self, work: dict, is_extra: bool = False, _attempt: int = 0) -> None:
        """为作品评分"""
        try:
            if _attempt == 0:
                delay = self.config.get_wait_time()
                self.logger.info(f"等待 {delay:.1f} 秒后继续...")
                time.sleep(delay)

            csrf = str(self.session.cookies["__csrf"])
            score, tag = self._get_score_and_tag(work, is_extra=is_extra)
            
            data = {
                "taskId": self.task_id,
                "workId": work['id'],
                "score": score,
                "tags": tag,
                "customTags": "%5B%5D",
                "comment": "",
                "syncYunCircle": "true",
                "csrf_token": csrf
            }
            
            # 额外任务需要添加标记
            if is_extra:
                data["extraResource"] = "true"
            
            params = self.encoder.encode(data)
            
            self.logger.debug(
                f"评分请求: work={work['id']}, score={score}, is_extra={is_extra}"
            )
            
            response = self.session.post(
                url=f'{self.sign_url}?csrf_token={csrf}',
                data=params,
                timeout=float(self.config.get("request_timeout", 20)),
            ).json()
            
            self.logger.debug(f"评分响应码: {response.get('code')}")
            
            if response["code"] == 200:
                self.logger.info(f'{work["name"]}「{work["authorName"]}」评分完成：{score}分')
            else:
                error_msg = response.get('message') or response.get('msg', '未知错误')
                if "频繁" in error_msg:
                    max_retries = int(self.config.get("max_retries", 3))
                    if _attempt >= max_retries:
                        raise RuntimeError(f"遇到频率限制，已达到最大重试次数 {max_retries}")
                    retry_delay = self.config.get_wait_time()
                    self.logger.info(f"遇到频率限制，等待 {retry_delay:.1f} 秒后重试...")
                    time.sleep(retry_delay)
                    self.sign(work, is_extra, _attempt + 1)
                elif response["code"] == 405 and "资源状态异常" in error_msg:
                    self.logger.warning(f'歌曲「{work["name"]}」资源状态异常，跳过')
                else:
                    raise RuntimeError(f"评分失败: {error_msg} (响应码: {response.get('code')})")
                
        except Exception as e:
            self.logger.error(f'歌曲「{work["name"]}」评分异常：{str(e)}')
            raise RuntimeError(f"评分过程出错: {str(e)}")
