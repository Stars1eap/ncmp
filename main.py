import os
import sys
from datetime import datetime

import requests

from src.core.bot import MusicPartnerBot
from src.core.human_scheduler import HumanSchedule
from src.core.partner_progress import PartnerProgress
from src.utils.config import Config
from src.utils.logger import Logger
from src.utils.notification import NotificationService
from src.validators.cookie import CookieValidator


def write_actions_summary(result: str, detail: str) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return

    cron = os.getenv("NCMP_SCHEDULE_CRON")
    if cron:
        trigger = f"定时触发（UTC cron：`{cron}`）"
    elif os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        trigger = "手动触发"
    else:
        trigger = None

    try:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(f"### Auto Score\n\n- **结果：{result}**\n")
            if trigger:
                summary.write(f"- 触发方式：{trigger}\n")
            summary.write(f"- {detail}\n\n")
    except OSError:
        print("无法写入 GitHub Actions 运行摘要", file=sys.stderr)


def main():
    logger = None
    notifier = None
    try:
        # 初始化基础组件
        config = Config()
        logger = Logger()
        notifier = NotificationService(config, logger)
        
        # 创建会话并设置Cookie
        session = requests.Session()
        session.cookies.set("MUSIC_U", config.get("Cookie_MUSIC_U"))
        session.cookies.set("__csrf", config.get("Cookie___csrf"))
        
        # 验证Cookie
        validator = CookieValidator(session, logger)
        is_valid, message = validator.validate()
        
        if not is_valid:
            logger.error(message)
            write_actions_summary("执行失败", "Cookie 校验未通过，请查看运行日志。")
            notifier.send_notification(
                "网易云音乐合伙人 - Cookie失效提醒", 
                f"请更新Cookie\n详细信息: {message}"
            )
            return 1

        progress = PartnerProgress(
            session,
            logger,
            request_timeout=float(config.get("request_timeout", 20)),
        )
        snapshot = progress.get_snapshot()
        target_integral = int(config.get("target_integral", 340))
        logger.info(
            f"本期积分 {snapshot.total_integral}/{target_integral}，"
            f"周期 {snapshot.start_date.isoformat()} 至 {snapshot.end_date.isoformat()}"
        )
        if snapshot.total_integral >= target_integral:
            reason = "本期已达到目标积分，无需继续评分"
            logger.end(f"✅ 跳过评分：{reason}")
            write_actions_summary("跳过评分", reason)
            return 0

        scheduler = HumanSchedule(config)
        plan = scheduler.build_plan(snapshot)
        date_only = os.getenv("GITHUB_EVENT_NAME") in {"schedule", "workflow_dispatch"}
        logger.info(scheduler.format_plan(plan, date_only=date_only))
        now = datetime.now(scheduler.timezone)
        checked_day = os.getenv("NCMP_CHECKED_DAY")
        if checked_day and now.date().isoformat() != checked_day:
            raise RuntimeError("检查完成记录后已跨日，停止本次执行，等待下一次调度")
        should_run, schedule_message = scheduler.should_run(
            plan,
            now=now,
            force=os.getenv("NCMP_FORCE_RUN", "").lower() in ("1", "true", "yes"),
            current_integral=snapshot.total_integral,
            date_only=date_only,
        )
        logger.info(schedule_message)
        if not should_run:
            logger.end("✅ 本次调度未命中，正常跳过")
            write_actions_summary("跳过评分", schedule_message)
            return 0
        
        # 运行主程序
        bot = MusicPartnerBot(config, logger, session, progress)
        success = bot.run()
        if success and date_only and os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                print("scored=true", file=output)
        
        # 处理执行结果
        end_message = "✅ 执行成功" if success else "❌ 执行失败"
        logger.end(end_message, not success)
        write_actions_summary(
            "执行成功" if success else "执行失败",
            schedule_message if success else "评分流程未成功完成，请查看运行日志。",
        )
        
        if not success:
            notifier.send_notification(
                "网易云音乐合伙人 - 执行失败提醒",
                "程序执行失败，请检查日志"
            )
        return 0 if success else 1
            
    except Exception as e:
        error_message = f"程序异常: {str(e)}"
        write_actions_summary("执行失败", "程序发生异常，请查看运行日志。")
        if logger:
            logger.error(error_message)
            logger.end("❌ 执行失败", True)
        else:
            print(error_message, file=sys.stderr)
        
        if notifier:
            try:
                notifier.send_notification(
                    "网易云音乐合伙人 - 异常提醒",
                    error_message
                )
            except Exception as notify_error:
                logger.error(f"发送异常通知时出错: {str(notify_error)}")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
