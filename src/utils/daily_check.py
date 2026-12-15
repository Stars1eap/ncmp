"""Check the daily Actions artifact before installing dependencies or loading platform credentials."""

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen


BEIJING = timezone(timedelta(hours=8))


def main(now=None):
    day = (now or datetime.now(BEIJING)).astimezone(BEIJING).date().isoformat()
    marker = f"ncmp-score-{day}"
    url = (f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}"
           f"/actions/artifacts?name={marker}")
    request = Request(url, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
    })
    # Fail closed on an API error. The next scheduled run can try again.
    with urlopen(request, timeout=20) as response:
        artifacts = json.load(response)["artifacts"]
    completed = any(a["name"] == marker and not a["expired"] for a in artifacts)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"day={day}", file=output)
        print(f"completed={str(completed).lower()}", file=output)
    if completed:
        message = f"北京时间 {day} 已成功执行，跳过本次重复运行。"
        print(message)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print(f"### Auto Score\n\n{message}", file=summary)


if __name__ == "__main__":
    main()
