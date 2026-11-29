"""AI投資團隊主程式入口。

用法：
  python main.py                  # 自動依台灣時間判斷早/午報，執行團隊分析並推播 LINE Flex Message
  python main.py --dry-run        # 執行完整分析與存檔，但不推播 LINE（本機測試用）
  python main.py --data-only      # 只測試抓取行情與新聞，不呼叫 Gemini API 也不推播 LINE
  python main.py --session morning
  python main.py --session afternoon
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from agents import InvestmentTeam, TeamReport
from data_collector import collect_all_market_data
from flex_builder import DEFAULT_REPORT_URL, build_investment_flex_message
from notifier import send_line_flex_push
from web_report import generate_web_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

PROJECT_NAME = "AI投資團隊"
TAIPEI_TZ = ZoneInfo("Asia/Taipei")
REPORTS_DIR = Path(__file__).resolve().parent / "reports"


def resolve_session(session_arg: str, now_tw: datetime) -> tuple[str, str, str]:
    if session_arg == "morning":
        return "morning", "早報", "早報（美股盤後＋台股開盤前瞻）"
    if session_arg == "afternoon":
        return "afternoon", "午報", "午報（台股盤後總結＋美股債券關注）"
    if now_tw.hour < 12:
        return "morning", "早報", "早報（美股盤後＋台股開盤前瞻）"
    return "afternoon", "午報", "午報（台股盤後總結＋美股債券關注）"


def save_markdown_report(
    now_tw: datetime,
    session_key: str,
    session_label: str,
    market_data: Dict[str, Any],
    report: TeamReport,
) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    date_str = now_tw.strftime("%Y-%m-%d")
    time_str = now_tw.strftime("%Y-%m-%d %H:%M")

    content = f"""# {PROJECT_NAME}報告｜{date_str} {session_label}

- **產出時間**：{time_str}（台灣時間）
- **資料涵蓋**：{market_data['stats']}
- **投資風格**：穩健成長（大型龍頭股 + ETF + 債券配置）

> 免責聲明：本報告由 {PROJECT_NAME} 自動蒐集公開行情與新聞整理而成，僅供投資研究與資訊參考，不構成任何買賣建議。

---

## 投資長（CIO）綜合報告

{report.cio_full_report}

---

## LINE 推播摘要（文字備份）

```text
{report.line_summary}
```

---

<details>
<summary>展開查看 4 位研究員原始會議紀錄</summary>

### 1. 台股研究員
{report.tw_analysis}

---

### 2. 美股研究員
{report.us_analysis}

---

### 3. 總經與債券分析師
{report.macro_bond_analysis}

---

### 4. 風控與反方審查員
{report.risk_review}

</details>
"""

    file_path = REPORTS_DIR / f"{date_str}_{session_key}.md"
    latest_path = REPORTS_DIR / "latest.md"
    file_path.write_text(content, encoding="utf-8")
    latest_path.write_text(content, encoding="utf-8")
    logger.info("已儲存完整報告：%s", file_path)
    return file_path


def main() -> int:
    load_dotenv()

    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME}（台股/美股/債券）")
    parser.add_argument(
        "--session",
        choices=["auto", "morning", "afternoon"],
        default="auto",
        help="指定早報或午報（預設依台灣時間自動判斷）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="執行 AI 分析與存檔，但跳過 LINE 推播",
    )
    parser.add_argument(
        "--data-only",
        action="store_true",
        help="只測試抓取台股/美股/債券行情與新聞，不呼叫 Gemini API",
    )
    args = parser.parse_args()

    now_tw = datetime.now(TAIPEI_TZ)
    session_key, session_short, session_label = resolve_session(args.session, now_tw)
    date_str = now_tw.strftime("%Y-%m-%d")
    run_time_str = now_tw.strftime("%Y-%m-%d %H:%M")

    logger.info("=== 啟動 %s｜%s｜%s ===", PROJECT_NAME, run_time_str, session_label)

    # Step 1: 蒐集真實行情與新聞
    market_data = collect_all_market_data()

    if args.data_only:
        print("\n" + "=" * 60)
        print(market_data["tw_packet"][:1200])
        print("\n" + "=" * 60)
        print(market_data["us_packet"][:1200])
        print("\n" + "=" * 60)
        print(market_data["macro_bond_packet"][:1200])
        print("\n" + "=" * 60)
        logger.info("--data-only 測試成功！(%s)", market_data["stats"])
        return 0

    # Step 2: 確認 Gemini API Key 並召開 5 人團隊會議
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not gemini_key or gemini_key == "your_gemini_api_key_here":
        logger.error("找不到 GEMINI_API_KEY！請先在 .env 或 GitHub Secrets 設定。")
        return 1

    team = InvestmentTeam(api_key=gemini_key)
    report = team.run_meeting(
        market_data=market_data,
        session_label=session_label,
        session_short=session_short,
        run_time_str=run_time_str,
        date_str=date_str,
    )

    # Step 3: 儲存完整 Markdown 報告與手機版 GitHub Pages HTML 報告
    save_markdown_report(now_tw, session_key, session_label, market_data, report)
    generate_web_report(now_tw, session_key, session_short, session_label, market_data, report)

    # Step 4: 組裝 4 頁 LINE Flex Message 金融卡片（即時報價直接由 metrics_map 校準）
    report_url = os.getenv("GITHUB_REPORT_URL", DEFAULT_REPORT_URL).strip() or DEFAULT_REPORT_URL
    flex_message = build_investment_flex_message(
        flex_data=report.flex_data,
        metrics_map=market_data["metrics_map"],
        date_str=date_str,
        session_short=session_short,
        report_url=report_url,
    )
    flex_size = len(json.dumps(flex_message, ensure_ascii=False).encode("utf-8"))
    logger.info("已組裝 4 頁 Flex Message 卡片（大小：%d bytes）", flex_size)

    print("\n================ 報告摘要預覽 ================\n")
    print(report.line_summary)
    print("\n==============================================\n")

    # Step 5: 推播到 LINE
    if args.dry_run:
        logger.info("已啟用 --dry-run，略過 LINE 推播。")
        return 0

    line_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    line_user_id = os.getenv("LINE_USER_ID", "").strip()
    if not line_token or not line_user_id:
        logger.error(
            "找不到 LINE_CHANNEL_ACCESS_TOKEN 或 LINE_USER_ID，無法推播！"
            "（如果只想測試分析，可加上 --dry-run）"
        )
        return 1

    send_line_flex_push(
        channel_access_token=line_token,
        user_ids_raw=line_user_id,
        flex_message=flex_message,
        fallback_text=report.line_summary,
    )
    logger.info("=== 本次 %s 會議與 LINE Flex Message 推播全部完成！ ===", PROJECT_NAME)
    return 0


if __name__ == "__main__":
    sys.exit(main())
