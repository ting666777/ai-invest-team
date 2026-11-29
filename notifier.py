"""LINE Messaging API 推播模組。

免費方案每月有 200 則推播額度。
平日早晚各推 1 則（單則訊息），一個月約 44 則，完全在免費額度內！
"""

from __future__ import annotations

import logging
from typing import List

import requests

logger = logging.getLogger(__name__)

LINE_PUSH_ENDPOINT = "https://api.line.me/v2/bot/message/push"
MAX_LINE_TEXT_LEN = 4800  # LINE 單則文字上限 5000 字，預留安全緩衝


def _prepare_message(text: str) -> str:
    cleaned = text.strip()
    if len(cleaned) <= MAX_LINE_TEXT_LEN:
        return cleaned
    return cleaned[: MAX_LINE_TEXT_LEN - 30] + "\n\n...（完整報告請見 GitHub reports 資料夾）"


def send_line_push(channel_access_token: str, user_ids_raw: str, message: str) -> None:
    """透過 LINE Messaging API 推播訊息給指定 User ID（支援逗號分隔多人）。"""
    user_ids: List[str] = [uid.strip() for uid in user_ids_raw.split(",") if uid.strip()]
    if not user_ids:
        raise ValueError("LINE_USER_ID 未設定或格式空白。")

    payload_text = _prepare_message(message)
    headers = {
        "Authorization": f"Bearer {channel_access_token}",
        "Content-Type": "application/json",
    }

    for uid in user_ids:
        body = {
            "to": uid,
            "messages": [
                {
                    "type": "text",
                    "text": payload_text,
                }
            ],
        }
        resp = requests.post(LINE_PUSH_ENDPOINT, headers=headers, json=body, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(
                f"LINE 推播失敗 (status={resp.status_code}): {resp.text}"
            )
        logger.info("已成功推播 LINE 報告給 %s...（字數：%d）", uid[:6], len(payload_text))
