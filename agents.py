"""AI投資團隊 — 5 人多代理人研究系統（Multi-Agent Orchestrator）。

分工架構：
1. 台股研究員 (Taiwan Equity Analyst)
2. 美股研究員 (US Equity Analyst)
3. 總經與債券分析師 (Macro & Bond Analyst)
4. 風控審查員 (Risk & Contrarian Reviewer)
5. 投資長 CIO (Chief Investment Officer)

風格準則：不使用多餘表情符號，精簡扼要但具備數據深度與明確觀點。
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Dict, List

from google import genai
from google.genai import types

from config import INVESTMENT_STYLE

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-4-hydrogen"
FALLBACK_MODELS: List[str] = [
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]


@dataclass
class TeamReport:
    tw_analysis: str
    us_analysis: str
    macro_bond_analysis: str
    risk_review: str
    cio_full_report: str
    line_summary: str


class InvestmentTeam:
    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=45000),
        )
        preferred = (model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)).strip() or DEFAULT_MODEL
        self.model = preferred

    def _call_agent(
        self,
        role_name: str,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.25,
        max_rounds: int = 2,
    ) -> str:
        """呼叫單一位 AI 研究員，遇到 503/504/429 立即輪換健康模型，最多跑兩輪。"""
        candidate_models = [self.model] + [m for m in FALLBACK_MODELS if m != self.model]
        last_err: Exception | None = None

        for round_idx in range(1, max_rounds + 1):
            for model_name in candidate_models:
                logger.info("正在派工給 [%s]（模型：%s）...", role_name, model_name)
                try:
                    response = self.client.models.generate_content(
                        model=model_name,
                        contents=user_prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=temperature,
                        ),
                    )
                    text = (response.text or "").strip()
                    if not text:
                        raise ValueError(f"{role_name} 回傳空白內容")
                    if model_name != self.model:
                        logger.info("已自動切換使用穩定模型：%s", model_name)
                        self.model = model_name
                    time.sleep(1.5)
                    return text
                except Exception as exc:
                    last_err = exc
                    logger.warning(
                        "[%s] 模型 %s 失敗（第 %d 輪）：%s，立即切換下一個備援模型...",
                        role_name,
                        model_name,
                        round_idx,
                        str(exc)[:140],
                    )
                    time.sleep(2.0)

            if round_idx < max_rounds:
                logger.warning("[%s] 本輪所有模型皆暫時忙碌，8 秒後進行下一輪重試...", role_name)
                time.sleep(8.0)

        raise RuntimeError(f"[{role_name}] 所有模型皆呼叫失敗：{last_err}")

    def run_meeting(
        self,
        market_data: Dict[str, str],
        session_label: str,
        run_time_str: str,
    ) -> TeamReport:
        common_rules = (
            f"專案名稱：AI投資團隊。\n"
            f"目前時間：{run_time_str}（台灣時間），場次：{session_label}。\n"
            f"投資風格：{INVESTMENT_STYLE}。\n"
            "嚴格規範：\n"
            "1. 全程使用繁體中文。\n"
            "2. 禁止使用任何表情符號（Emoji），僅使用純文字、中括號標題與項目符號排版。\n"
            "3. 文字必須精簡凝練但言之有物，禁止空洞客套話；每個觀點都須附帶真實數據與具體邏輯。\n"
            "4. 所有價格、漲跌幅、均線乖離、RSI、量比、殖利率皆須嚴格引用提供的真實數據表，嚴禁杜撰。\n"
            "5. 立場客觀理性，清楚說明「為何相對樂觀」與「轉弱警戒條件」，不可保證獲利。"
        )

        # Agent 1: 台股研究員
        tw_analysis = self._call_agent(
            role_name="台股研究員",
            system_instruction=(
                "你是 AI投資團隊的台灣股市研究員，負責分析加權指數、大型權值股、核心 ETF、"
                "台積電 ADR / 費半與匯率連動、均線乖離與 RSI 動能。\n"
                + common_rules
            ),
            user_prompt=(
                "請根據以下台股與連動數據，撰寫精簡且有實質判讀的研究備忘錄（約 300～450 字）：\n"
                "1. 盤勢定調：加權指數結構、費半/TSM ADR 連動與台幣匯率影響。\n"
                "2. 相對樂觀標的（2～3 檔）：列出代號、最新價、關鍵指標（漲跌幅/乖離/RSI/量比）與看多依據。\n"
                "3. 偏弱或需觀望標的（1～2 檔）：簡述壓力來源。\n\n"
                f"{market_data['tw_packet']}"
            ),
        )

        # Agent 2: 美股研究員
        us_analysis = self._call_agent(
            role_name="美股研究員",
            system_instruction=(
                "你是 AI投資團隊的美國股市研究員，負責分析 S&P 500、Nasdaq、費半、VIX、"
                "大型龍頭股與美股核心 ETF。\n"
                + common_rules
            ),
            user_prompt=(
                "請根據以下美股數據與新聞，撰寫精簡且有實質判讀的研究備忘錄（約 300～450 字）：\n"
                "1. 大盤結構與風險情緒：從指數走勢與 VIX 判讀市場強弱。\n"
                "2. 相對樂觀標的（2～3 檔）：列出代號、最新價、技術位階與基本面/新聞支撐理由。\n"
                "3. 動能轉弱或高檔承壓標的（1～2 檔）：說明原因。\n\n"
                f"{market_data['us_packet']}"
            ),
        )

        # Agent 3: 總經與債券分析師
        macro_bond_analysis = self._call_agent(
            role_name="總經與債券分析師",
            system_instruction=(
                "你是 AI投資團隊的總經與債券分析師，專精解讀美債殖利率（10Y/30Y/短債）、"
                "TLT/IEF/SHY/BND/LQD/00679B 等債券 ETF、美元與黃金避險訊號。\n"
                + common_rules
            ),
            user_prompt=(
                "請根據以下債券與總經數據，撰寫精簡且有實質判讀的研究備忘錄（約 300～450 字）：\n"
                "1. 殖利率判讀：10年期與短債利率水準對股市估值是順風還是逆風。\n"
                "2. 債券配置偏好：在短債（SHY）、中債（IEF/BND）、長債（TLT/00679B）與投資級債（LQD）中，目前哪一類風險報酬比最佳，附數據說明。\n"
                "3. 美元與黃金釋放的資金避險訊號。\n\n"
                f"{market_data['macro_bond_packet']}"
            ),
        )

        # Agent 4: 風控與反方審查員
        risk_review = self._call_agent(
            role_name="風控審查員",
            system_instruction=(
                "你是 AI投資團隊的風控與反方審查員。你的職責是冷靜挑戰前三位研究員的樂觀觀點：\n"
                "- 指出過熱（RSI > 70）或弱勢深跌接刀（月季線顯著負乖離）的潛在陷阱。\n"
                "- 檢視殖利率、VIX 與股市看法是否存在矛盾。\n"
                "- 檢視科技/半導體集中度風險。\n"
                "- 明確給出整體風險等級：[風險等級：低 / 中 / 中偏高 / 高]（嚴禁使用 Emoji）。\n"
                + common_rules
            ),
            user_prompt=(
                "請審查以下三位研究員的報告，精簡列出最重要的 3～4 項核心風險與反方提醒（約 250～380 字）：\n\n"
                f"[台股研究員]\n{tw_analysis}\n\n"
                f"[美股研究員]\n{us_analysis}\n\n"
                f"[總經與債券分析師]\n{macro_bond_analysis}"
            ),
        )

        # Agent 5A: 投資長 CIO - 完整 Markdown 報告
        cio_full_report = self._call_agent(
            role_name="投資長 CIO（完整報告）",
            system_instruction=(
                "你是 AI投資團隊的投資長（CIO），負責整合四位成員的研究，產出精簡、高密度、"
                "可直接作為投資研究參考的 Markdown 決策摘要。\n"
                + common_rules
            ),
            user_prompt=(
                f"請整合以下四位成員報告，撰寫「AI投資團隊｜{session_label}」綜合報告（Markdown 格式，完全禁用 Emoji）：\n"
                "章節結構：\n"
                "1. ### 核心結論（3 點條列掌握台股、美股、美債與整體風險等級）\n"
                "2. ### 相對樂觀觀察名單（分台股、美股、債券各列 2 檔；每檔包含：最新價/漲跌、看多依據、關鍵觀察位階與風險點）\n"
                "3. ### 穩健成長配置觀點（股債節奏與進出紀律建議，如分批佈局或防禦比例）\n"
                "4. ### 風控紅線與後續追蹤（列出接下來最該盯緊的 2～3 個指標或事件）\n\n"
                f"[台股研究員]\n{tw_analysis}\n\n"
                f"[美股研究員]\n{us_analysis}\n\n"
                f"[總經與債券分析師]\n{macro_bond_analysis}\n\n"
                f"[風控審查員]\n{risk_review}"
            ),
        )

        # Agent 5B: 投資長 CIO - LINE 推播精華版（無 Emoji、精簡高資訊密度）
        line_summary = self._call_agent(
            role_name="投資長 CIO（LINE 推播精華）",
            system_instruction=(
                "你是 AI投資團隊的投資長（CIO），請將完整報告濃縮為適合手機 LINE 閱讀的純文字推播。\n"
                "格式硬性規定：\n"
                "1. 完全不要使用任何表情符號（Emoji），也不要使用 Markdown 語法（不要用 **、##、表格）。\n"
                "2. 使用乾淨的中括號標題（例如 [市場速覽]）與條列符號（-），行距清爽、資訊密度高。\n"
                "3. 總字數控制在 800～1,250 中文字以內，確保重點紮實、無廢話，且只佔用 1 則 LINE 額度。\n"
                "4. 固定結構：\n"
                "   第一行：AI投資團隊｜YYYY-MM-DD 早報/午報｜風險等級：X\n"
                "   [市場速覽]（台股、美股、10年美債/VIX 各 1 行，含關鍵數字與解讀）\n"
                "   [相對樂觀觀察名單]（分 台股 / 美股 / 債券，各列 1～2 檔，寫明價位、漲跌與實質理由）\n"
                "   [配置與風控重點]（2～3 條具體紀律與風險警戒條件）\n"
                "   末行：註：本內容為 AI 資料整理，僅供研究參考，非投資建議。\n"
                + common_rules
            ),
            user_prompt=f"請將以下報告濃縮成手機 LINE 純文字精華版：\n\n{cio_full_report}",
            temperature=0.2,
        )

        return TeamReport(
            tw_analysis=tw_analysis,
            us_analysis=us_analysis,
            macro_bond_analysis=macro_bond_analysis,
            risk_review=risk_review,
            cio_full_report=cio_full_report,
            line_summary=line_summary,
        )
