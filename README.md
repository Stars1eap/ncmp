# ncmp

ncmp(NetEase Cloud Music Partner/网易云音乐合伙人)

基于 Python 的网易云音乐-音乐合伙人任务脚本，支持本地运行和 GitHub Actions 自动执行。

## 功能特点

- 全自动完成音乐合伙人日常任务
  - 完成每日5个基础任务
  - 完成每日7个额外评分任务
- 便捷的部署方式
  - 支持本地手动运行
  - 支持 GitHub Actions 自动执行
- 完善的通知机制
  - Cookie 失效自动发送邮件提醒
- 一次配置持续使用
  - 支持自动登录账号并刷新Cookie，基于[pyncm](https://github.com/mos9527/pyncm)库

## 拟人化周期调度

项目会通过平台接口读取当前周期的起止日期和本期累计积分，并按周期生成一套稳定、可复现的执行计划：

- 根据剩余目标分数和每日预计积分自动计算所需活跃次数，不再使用固定天数
- 活跃日之间按 `1-4` 天步长无规则分布，中间可以自然出现一两天停顿
- 如果接近周期结束仍未达到目标，程序会自动启用周期末尾补跑日
- 本地运行时，每个活跃日默认在 `08:00-09:00` 之间随机生成一个分钟级计划时间，最晚可在 `14:59` 启动
- GitHub Actions 每天错峰检查六次，以实际启动时的北京时间日期判断活跃日或周期末补跑日；当天评分流程成功后，后续检查直接跳过。
- 基础任务与额外任务内部随机调整作品顺序
- 基础评分默认从 `3/4` 分随机选择，额外评分默认从 `2/3/4` 分随机选择
- 每次评分前读取平台本期总分，达到 `340` 分后立即停止
- 同一个周期、同一个随机种子会生成相同计划，便于实验复现；不同周期会自动生成不同计划

这里的随机化用于模拟不同的活跃日和任务顺序。GitHub Actions 的定时任务可能延迟或跳过，不能保证精确到分钟执行。

## 使用前准备

如果你从来没有接触过GitHub Actions以及Cookies相关的网络知识，请戳[ncmp 使用指北](https://blog.nyaashino.com/post/ncmp_quickstart)。

### 获取网易云音乐 Cookie

1. 登录[网易云音乐网页版](https://music.163.com/)
2. 打开浏览器开发者工具（F12）
3. 切换到 Network（网络）选项卡
4. 刷新页面，在请求中找到 cookie 中的 `MUSIC_U` 和 `__csrf` 值

### Cookie自动刷新配置（可选）

为了让Cookie自动刷新功能正常工作，您需要创建一个具有特定权限的GitHub Personal Access Token (PAT)。以下是详细步骤：

#### 1. 创建GitHub Personal Access Token

1. 登录您的 GitHub 账号
2. 访问 [Token设置页面](https://github.com/settings/tokens)
3. 点击"Generate new token" > "Fine-grained tokens" or "Generate new token (classic)"
4. 在"Note"字段给您的Token起一个描述性名称，如"NCMP Cookie Refresh"
5. 设置 Token 有效期

#### 2. 选择正确的权限范围

您只需要为 Token 配置最小必要的权限。
如果使用 Fine-grained tokens (更精细的权限控制):

1. 选择只对您的ncmp仓库有效
2. 将 "secrets" 设为 "Read and write"

如果使用 Generate new token (classic):

**如果是公开仓库**，选择以下权限：

- `repo` > `public_repo` (仅访问公开仓库)
- `codespace` > `codespace:secrets`

**如果是私有仓库**，选择以下权限：

- `repo` (完整的仓库访问，包括私有仓库)
- `codespace` > `codespace:secrets`

#### 3. 保存Token

1. 滚动到页面底部，点击"Generate token"
2. **立即复制生成的token**（离开页面后将无法再次查看）
3. 将复制的token添加到您fork的ncmp仓库的GitHub Secrets中，命名为`GH_TOKEN`

#### 4. 添加额外的自动刷新Cookie所需Secrets

在仓库的Secrets中添加以下内容：

- `NETEASE_PHONE`: 您的网易云音乐账号手机号
- 网易云音乐账号密码（2选1，强烈建议使用MD5加密密码）
  - `NETEASE_PASSWORD`: 明文密码
  - `NETEASE_MD5_PASSWORD`: MD5加密密码
- `GH_TOKEN`: 刚才创建的GitHub Token

#### 5. 启用自动刷新工作流

- 确保仓库中`.github/workflows/refresh_cookie.yml`工作流已启用
- 您可以在Actions页面手动运行"Cookie Refresh"工作流测试配置是否正确

### 配置邮箱通知（可选）

支持所有提供 SMTP 服务的邮箱，以下是常见邮箱的配置示例：

1. Gmail (推荐)

   ```json
   {
     "notify_email": "your.email@gmail.com",
     "email_password": "YOUR_APP_SPECIFIC_PASSWORD",
     "smtp_server": "smtp.gmail.com",
     "smtp_port": 465
   }
   ```

   注意：Gmail 需要开启两步验证并使用应用专用密码

2. QQ邮箱

   ```json
   {
     "notify_email": "your_qq@qq.com",
     "email_password": "YOUR_AUTH_CODE",
     "smtp_server": "smtp.qq.com",
     "smtp_port": 465
   }
   ```

   注意：需要在QQ邮箱设置中开启SMTP服务并获取授权码

## 使用方法

### 方式一：本地手动执行

1. 克隆仓库到本地：

   ```bash
   git clone https://github.com/Stars1eap/ncmp.git
   cd ncmp
   ```

2. 安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

3. 复制并编辑配置文件：

   ```bash
   cp config/setting.example.json config/setting.json
   ```

4. 编辑 `config/setting.json`，填写以下配置：

   ```json
   {
     "Cookie_MUSIC_U": "YOUR_MUSIC_U_COOKIE",
     "Cookie___csrf": "YOUR_CSRF_TOKEN",
     "notify_email": "your.email@gmail.com",
     "email_password": "YOUR_APP_SPECIFIC_PASSWORD",
     "smtp_server": "smtp.gmail.com",
     "smtp_port": 465,
     "wait_time_min": 15,
     "wait_time_max": 20,
     "full_extra_tasks": false,
     "target_integral": 340,
     "schedule_seed": "请填写任意稳定的随机种子",
     "expected_daily_integral": 23,
     "active_days_buffer_max": 3,
     "active_day_gap_min": 1,
     "active_day_gap_max": 4,
     "run_window_start_hour": 8,
     "run_window_end_hour": 9,
     "schedule_latest_start_hour": 14,
     "schedule_timezone": "Asia/Shanghai",
     "randomize_work_order": true,
     "score_choices": [3, 4],
     "extra_score_choices": [2, 3, 4]
   }
   ```

   `schedule_seed` 只用于生成每期计划，不是账号密码，但应保持稳定；修改后当前周期及以后周期的计划都会重新生成。

5. 运行测试脚本确认配置正确：

   ```bash
   python tests/test_auto_score.py
   ```

6. 运行主程序：

   ```bash
   python main.py
   ```

### 方式二：GitHub Actions 自动执行

1. Fork 本仓库到你的 GitHub 账号

2. 配置 GitHub Secrets：
   在你 fork 的仓库中，进入 Settings -> Secrets and variables -> Actions，添加以下配置：
   - `MUSIC_U`：网易云音乐 MUSIC_U Cookie
   - `CSRF`：网易云音乐 CSRF Token
   - `NOTIFY_EMAIL`：邮箱地址（可选）
   - `EMAIL_PASSWORD`：邮箱密码（可选）
   - `SMTP_SERVER`：smtp.gmail.com（可选）
   - `SMTP_PORT`：465（可选）
   - `WAIT_TIME_MIN`：最小等待时间（可选，默认15）
   - `WAIT_TIME_MAX`：最大等待时间（可选，默认20）
   - `FULL_EXTRA_TASKS`: 是否完成所有的额外任务 (可选，默认False)
   - `SCORE`：评分策略（可选，默认3）
   - `NCMP_SCHEDULE_SEED`：周期计划随机种子，建议配置一个固定值

   在同一页面的 **Variables** 标签可选配置（不要放在 Secrets 标签）：
   - `TARGET_INTEGRAL`：本期停止积分，默认 `340`
   - `EXPECTED_DAILY_INTEGRAL`：计算所需活跃日时采用的每日预计积分，默认 `23`
   - `ACTIVE_DAYS_BUFFER_MAX`：在最低所需活跃日外增加的随机缓冲，默认最多 `3` 天
   - `ACTIVE_DAY_GAP_MIN` / `ACTIVE_DAY_GAP_MAX`：相邻活跃日间隔范围，默认 `1` / `4`
   - `RANDOMIZE_WORK_ORDER`：是否随机任务顺序，默认 `true`
   - `SCORE_CHOICES`：基础评分可选值，默认 `3,4`
   - `EXTRA_SCORE_CHOICES`：额外评分可选值，默认 `2,3,4`
   - `REQUEST_TIMEOUT`：请求超时秒数，默认 `20`

3. 在 Actions 中启用 **Auto Score**（fork 的定时工作流可能需要单独点 **Enable workflow**）：
   - 每天北京时间 `01:07`、`05:23`、`09:37`、`13:17`、`17:43`、`21:27` 计划触发。GitHub 可能延迟或漏发；多次检查降低漏跑概率，但不保证每天都能触发。
   - 定时和手动运行共用串行队列和当天的完成记录。符合日期计划且评分流程成功时，上传只含日期的 `ncmp-score-YYYY-MM-DD` 产物，保留 3 天。后续检查发现当天记录后跳过，不再安装依赖或访问评分平台。请勿在当天删除该产物或对应的运行记录。
   - 非活跃日、已达积分目标或执行失败都不写完成记录。查询记录失败时停止本次运行，等待下次检查。若评分完成后上传标记失败，后续检查可能再次进入评分流程。
   - 手动 **Run workflow** 勾选 `force_run` 可绕过日期计划，但不会绕过每日去重、积分上限或 Cookie 校验。使用默认的 `GITHUB_TOKEN` 读取产物，无需新建 Secret。
   - 在对应运行的 **Summary** 查看执行结果和跳过原因；绿色 `Success` 不代表一定提交了评分。
   - **Refresh Cookie** 是独立可选的工作流。需要自动刷新时先配置前文所列的账号与 GitHub 凭据，再在它的页面单独启用。

## 注意事项

- 目前仅对 Gmail/QQ邮箱 进行了验证，其他邮箱可能需要自行测试
- 邮箱密码为授权码，而非邮箱登录密码
- 任务提交默认添加了 15-20 秒的等待时间，避免被检测异常
- 建议使用 GitHub Actions 的定时任务功能，避免遗漏每日任务
- 网易云音乐的 Cookie 两周左右就会过期，建议配置邮箱以便及时收到失效通知
- Cookie 自动刷新使用了[pyncm](https://github.com/mos9527/pyncm)库进行登陆，如果使用明文会自动将密码进行md5加密

## 声明

- 本项目仅供学习交流使用
- 不得用于商业用途
- 使用本脚本产生的一切后果由使用者自行承担

## 致谢

- [qinglong-sign](https://github.com/KotoriMinami/qinglong-sign)
- [CloudMusicBot](https://github.com/C20C01/CloudMusicBot)
- [NeteaseCloudMusicApi](https://github.com/Binaryify/NeteaseCloudMusicApi)
- [pyncm](https://github.com/mos9527/pyncm)

## 反馈

使用过程中如果有任何问题或者建议，欢迎在[Issues](https://github.com/Stars1eap/ncmp/issues)中提出。

- 邮箱：[nyaashino@gmail.com](mailto:nyaashino@gmail.com)

如果觉得这个项目对你有帮助，欢迎给个 Star 支持一下~
