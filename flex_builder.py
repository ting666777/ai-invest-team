"""LINE Flex Message 金融資訊卡片建構器（4 頁滑動式 Carousel）。

設計原則（遵循 GEMINI.md）：
- 零多餘表情符號，以專業金融深色標頭、清晰層級與真實數據對齊呈現
- 價格、漲跌幅、20日動能、月線乖離與 RSI14 全數由 metrics_map 真實數據強制回填，杜絕抄錯數字
- 採台灣看盤習慣：漲為紅色 (#DC2626)、跌為綠色 (#16A34A)、平盤灰 (#475569)
- 整套 4 頁 Carousel 屬於單一 Flex Message 物件，單次推播僅消耗 1 則 LINE 額度
"""

from __future__ import annotations

from typing import Any, Dict, List

from data_collector import AssetMetrics

# 色彩規範（專業投研風格）
COLOR_NAVY = "#0F172A"
COLOR_SLATE_DARK = "#1E293B"
COLOR_BOND_BLUE = "#17375E"
COLOR_RISK_DARK = "#3B1822"
COLOR_BG_SOFT = "#F8FAFC"
COLOR_BORDER = "#E2E8F0"
COLOR_TEXT_MAIN = "#0F172A"
COLOR_TEXT_SUB = "#475569"
COLOR_TEXT_MUTED = "#64748B"

# 台股看盤色：紅漲綠跌
COLOR_UP = "#DC2626"
COLOR_DOWN = "#15803D"
COLOR_FLAT = "#475569"

DEFAULT_REPORT_URL = "https://github.com/ting666777/ai-invest-team/blob/main/reports/latest.md"


def _safe_text(val: Any, fallback: str = "-") -> str:
    s = str(val).strip() if val is not None else ""
    return s if s else fallback


def _pct_color(val: float | None) -> str:
    if val is None or abs(val) < 0.005:
        return COLOR_FLAT
    return COLOR_UP if val > 0 else COLOR_DOWN


def _fmt_pct(val: float | None) -> str:
    if val is None:
        return "-"
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.2f}%"


def _risk_badge_style(risk_level: str) -> tuple[str, str]:
    """依風險等級回傳 (底色, 文字色)。"""
    lv = risk_level.strip()
    if "高" in lv and "中" not in lv:
        return "#DC2626", "#FFFFFF"
    if "中偏高" in lv or "偏高" in lv:
        return "#EA580C", "#FFFFFF"
    if "中" in lv:
        return "#D97706", "#FFFFFF"
    return "#15803D", "#FFFFFF"


def _kpi_tile(label: str, metric: AssetMetrics | None, is_yield: bool = False) -> Dict[str, Any]:
    """單一市場關鍵指標小卡片（用於第 1 頁 2x3 儀表板）。"""
    if metric is None:
        price_str = "-"
        chg_str = "-"
        chg_color = COLOR_FLAT
    else:
        price_str = f"{metric.price:.2f}%" if is_yield else f"{metric.price:,.2f}"
        chg_str = _fmt_pct(metric.change_1d_pct)
        chg_color = _pct_color(metric.change_1d_pct)

    return {
        "type": "box",
        "layout": "vertical",
        "flex": 1,
        "backgroundColor": COLOR_BG_SOFT,
        "cornerRadius": "8px",
        "paddingAll": "8px",
        "borderColor": COLOR_BORDER,
        "borderWidth": "light",
        "contents": [
            {
                "type": "text",
                "text": label,
                "size": "xxs",
                "color": COLOR_TEXT_MUTED,
                "weight": "bold",
            },
            {
                "type": "text",
                "text": price_str,
                "size": "sm",
                "color": COLOR_TEXT_MAIN,
                "weight": "bold",
                "margin": "xs",
            },
            {
                "type": "text",
                "text": chg_str,
                "size": "xxs",
                "color": chg_color,
                "weight": "bold",
                "margin": "xs",
            },
        ],
    }


def _build_overview_bubble(
    flex_data: Dict[str, Any],
    metrics_map: Dict[str, AssetMetrics],
    date_str: str,
    session_short: str,
) -> Dict[str, Any]:
    risk_level = _safe_text(flex_data.get("risk_level"), "中")
    badge_bg, badge_fg = _risk_badge_style(risk_level)
    headline = _safe_text(flex_data.get("headline"), "台美股債跨市場動態彙整")
    brief = flex_data.get("market_brief") or {}

    row1 = {
        "type": "box",
        "layout": "horizontal",
        "spacing": "sm",
        "contents": [
            _kpi_tile("台灣加權", metrics_map.get("^TWII")),
            _kpi_tile("S&P 500", metrics_map.get("^GSPC")),
            _kpi_tile("費城半導體", metrics_map.get("^SOX")),
        ],
    }
    row2 = {
        "type": "box",
        "layout": "horizontal",
        "spacing": "sm",
        "margin": "sm",
        "contents": [
            _kpi_tile("10年美債", metrics_map.get("^TNX"), is_yield=True),
            _kpi_tile("VIX 恐慌", metrics_map.get("^VIX")),
            _kpi_tile("美元/台幣", metrics_map.get("TWD=X")),
        ],
    }

    def brief_row(tag: str, text: str) -> Dict[str, Any]:
        return {
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "margin": "sm",
            "alignItems": "flex-start",
            "contents": [
                {
                    "type": "box",
                    "layout": "vertical",
                    "width": "44px",
                    "flex": 0,
                    "backgroundColor": "#E2E8F0",
                    "cornerRadius": "4px",
                    "paddingAll": "3px",
                    "justifyContent": "center",
                    "contents": [
                        {
                            "type": "text",
                            "text": tag,
                            "size": "xxs",
                            "color": COLOR_TEXT_MAIN,
                            "weight": "bold",
                            "align": "center",
                        }
                    ],
                },
                {
                    "type": "text",
                    "text": _safe_text(text),
                    "size": "xs",
                    "color": COLOR_TEXT_MAIN,
                    "wrap": True,
                    "flex": 1,
                },
            ],
        }

    return {
        "type": "bubble",
        "size": "mega",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": COLOR_NAVY,
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "box",
                    "layout": "horizontal",
                    "alignItems": "center",
                    "contents": [
                        {
                            "type": "text",
                            "text": "AI投資團隊",
                            "size": "lg",
                            "weight": "bold",
                            "color": "#FFFFFF",
                            "flex": 1,
                        },
                        {
                            "type": "box",
                            "layout": "vertical",
                            "flex": 0,
                            "backgroundColor": badge_bg,
                            "cornerRadius": "12px",
                            "paddingStart": "10px",
                            "paddingEnd": "10px",
                            "paddingTop": "3px",
                            "paddingBottom": "3px",
                            "contents": [
                                {
                                    "type": "text",
                                    "text": f"風險：{risk_level}",
                                    "size": "xxs",
                                    "color": badge_fg,
                                    "weight": "bold",
                                }
                            ],
                        },
                    ],
                },
                {
                    "type": "text",
                    "text": f"{date_str}｜{session_short}｜穩健成長策略",
                    "size": "xs",
                    "color": "#CBD5E1",
                    "margin": "xs",
                },
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "text",
                    "text": headline,
                    "size": "sm",
                    "weight": "bold",
                    "color": COLOR_TEXT_MAIN,
                    "wrap": True,
                },
                {
                    "type": "box",
                    "layout": "vertical",
                    "margin": "md",
                    "contents": [row1, row2],
                },
                {"type": "separator", "margin": "md", "color": COLOR_BORDER},
                {
                    "type": "text",
                    "text": "市場速覽",
                    "size": "xs",
                    "weight": "bold",
                    "color": COLOR_TEXT_MUTED,
                    "margin": "md",
                },
                brief_row("台股", brief.get("tw")),
                brief_row("美股", brief.get("us")),
                brief_row("總經", brief.get("macro")),
            ],
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "10px",
            "backgroundColor": COLOR_BG_SOFT,
            "contents": [
                {
                    "type": "text",
                    "text": "向左滑動檢視：台美股觀察 / 債券配置 / 風控紅線  (1/4)",
                    "size": "xxs",
                    "color": COLOR_TEXT_MUTED,
                    "align": "center",
                }
            ],
        },
    }


def _pick_card(pick: Dict[str, Any], metrics_map: Dict[str, AssetMetrics]) -> Dict[str, Any]:
    sym = _safe_text(pick.get("symbol"), "").upper()
    metric = metrics_map.get(sym)
    name = _safe_text(pick.get("name"), metric.name if metric else sym)
    tag = _safe_text(pick.get("tag"), "觀察標的")
    reason = _safe_text(pick.get("reason"))
    alert = _safe_text(pick.get("alert"))

    if metric is not None:
        price_str = f"{metric.price:,.2f}"
        chg_str = _fmt_pct(metric.change_1d_pct)
        chg_color = _pct_color(metric.change_1d_pct)
        sub_metrics = (
            f"20日 {_fmt_pct(metric.change_20d_pct)} | "
            f"月線 {_fmt_pct(metric.ma20_diff_pct)} | "
            f"RSI {metric.rsi14 if metric.rsi14 is not None else '-'}"
        )
    else:
        price_str = "-"
        chg_str = ""
        chg_color = COLOR_FLAT
        sub_metrics = "即時指標請見完整報告"

    return {
        "type": "box",
        "layout": "vertical",
        "backgroundColor": COLOR_BG_SOFT,
        "cornerRadius": "8px",
        "paddingAll": "10px",
        "borderColor": COLOR_BORDER,
        "borderWidth": "light",
        "margin": "sm",
        "contents": [
            {
                "type": "box",
                "layout": "horizontal",
                "alignItems": "center",
                "contents": [
                    {
                        "type": "text",
                        "text": f"{sym} {name}",
                        "size": "sm",
                        "weight": "bold",
                        "color": COLOR_TEXT_MAIN,
                        "flex": 1,
                        "wrap": True,
                    },
                    {
                        "type": "box",
                        "layout": "vertical",
                        "flex": 0,
                        "backgroundColor": "#E2E8F0",
                        "cornerRadius": "4px",
                        "paddingStart": "6px",
                        "paddingEnd": "6px",
                        "paddingTop": "2px",
                        "paddingBottom": "2px",
                        "contents": [
                            {
                                "type": "text",
                                "text": tag,
                                "size": "xxs",
                                "color": COLOR_TEXT_SUB,
                                "weight": "bold",
                            }
                        ],
                    },
                ],
            },
            {
                "type": "box",
                "layout": "horizontal",
                "margin": "xs",
                "alignItems": "center",
                "contents": [
                    {
                        "type": "text",
                        "text": price_str,
                        "size": "md",
                        "weight": "bold",
                        "color": COLOR_TEXT_MAIN,
                        "flex": 0,
                    },
                    {
                        "type": "text",
                        "text": chg_str or "-",
                        "size": "xs",
                        "weight": "bold",
                        "color": chg_color,
                        "margin": "sm",
                        "flex": 0,
                    },
                    {
                        "type": "text",
                        "text": sub_metrics,
                        "size": "xxs",
                        "color": COLOR_TEXT_MUTED,
                        "align": "end",
                        "flex": 1,
                    },
                ],
            },
            {
                "type": "text",
                "text": reason,
                "size": "xs",
                "color": COLOR_TEXT_MAIN,
                "wrap": True,
                "margin": "sm",
            },
            {
                "type": "text",
                "text": f"警戒：{alert}",
                "size": "xxs",
                "color": "#B45309",
                "wrap": True,
                "margin": "xs",
            },
        ],
    }


def _build_equities_bubble(
    flex_data: Dict[str, Any],
    metrics_map: Dict[str, AssetMetrics],
) -> Dict[str, Any]:
    tw_picks: List[Dict[str, Any]] = (flex_data.get("tw_picks") or [])[:2]
    us_picks: List[Dict[str, Any]] = (flex_data.get("us_picks") or [])[:2]

    body_contents: List[Dict[str, Any]] = [
        {
            "type": "text",
            "text": "台股相對樂觀標的",
            "size": "xs",
            "weight": "bold",
            "color": COLOR_TEXT_MUTED,
        }
    ]
    if tw_picks:
        body_contents.extend(_pick_card(p, metrics_map) for p in tw_picks)
    else:
        body_contents.append({"type": "text", "text": "本期暫無新增觀察標的", "size": "xs", "color": COLOR_TEXT_SUB, "margin": "xs"})

    body_contents.append({"type": "separator", "margin": "md", "color": COLOR_BORDER})
    body_contents.append(
        {
            "type": "text",
            "text": "美股相對樂觀標的",
            "size": "xs",
            "weight": "bold",
            "color": COLOR_TEXT_MUTED,
            "margin": "md",
        }
    )
    if us_picks:
        body_contents.extend(_pick_card(p, metrics_map) for p in us_picks)
    else:
        body_contents.append({"type": "text", "text": "本期暫無新增觀察標的", "size": "xs", "color": COLOR_TEXT_SUB, "margin": "xs"})

    return {
        "type": "bubble",
        "size": "mega",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": COLOR_SLATE_DARK,
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "text",
                    "text": "相對樂觀觀察｜台股 & 美股",
                    "size": "md",
                    "weight": "bold",
                    "color": "#FFFFFF",
                },
                {
                    "type": "text",
                    "text": "由即時行情校準報價，附月線乖離、RSI 與轉弱警戒",
                    "size": "xxs",
                    "color": "#CBD5E1",
                    "margin": "xs",
                },
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "14px",
            "contents": body_contents,
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "10px",
            "backgroundColor": COLOR_BG_SOFT,
            "contents": [
                {
                    "type": "text",
                    "text": "台股／美股研究員彙整  (2/4)",
                    "size": "xxs",
                    "color": COLOR_TEXT_MUTED,
                    "align": "center",
                }
            ],
        },
    }


def _bullet_item(index_label: str, text: str, accent_color: str = COLOR_SLATE_DARK) -> Dict[str, Any]:
    return {
        "type": "box",
        "layout": "horizontal",
        "spacing": "sm",
        "margin": "sm",
        "contents": [
            {
                "type": "text",
                "text": index_label,
                "size": "xs",
                "weight": "bold",
                "color": accent_color,
                "flex": 0,
            },
            {
                "type": "text",
                "text": _safe_text(text),
                "size": "xs",
                "color": COLOR_TEXT_MAIN,
                "wrap": True,
                "flex": 1,
            },
        ],
    }


def _build_bonds_bubble(
    flex_data: Dict[str, Any],
    metrics_map: Dict[str, AssetMetrics],
) -> Dict[str, Any]:
    bond_picks: List[Dict[str, Any]] = (flex_data.get("bond_picks") or [])[:2]
    notes: List[str] = (flex_data.get("allocation_notes") or [])[:3]

    body_contents: List[Dict[str, Any]] = [
        {
            "type": "text",
            "text": "債券相對樂觀配置",
            "size": "xs",
            "weight": "bold",
            "color": COLOR_TEXT_MUTED,
        }
    ]
    if bond_picks:
        body_contents.extend(_pick_card(p, metrics_map) for p in bond_picks)
    else:
        body_contents.append({"type": "text", "text": "本期維持防禦觀望", "size": "xs", "color": COLOR_TEXT_SUB, "margin": "xs"})

    body_contents.append({"type": "separator", "margin": "md", "color": COLOR_BORDER})
    body_contents.append(
        {
            "type": "text",
            "text": "穩健成長配置節奏",
            "size": "xs",
            "weight": "bold",
            "color": COLOR_TEXT_MUTED,
            "margin": "md",
        }
    )
    if notes:
        for i, note in enumerate(notes, 1):
            body_contents.append(_bullet_item(f"{i}.", note, COLOR_BOND_BLUE))
    else:
        body_contents.append({"type": "text", "text": "請參閱完整報告配置建議。", "size": "xs", "color": COLOR_TEXT_SUB, "margin": "xs"})

    return {
        "type": "bubble",
        "size": "mega",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": COLOR_BOND_BLUE,
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "text",
                    "text": "債券防禦與股債配置",
                    "size": "md",
                    "weight": "bold",
                    "color": "#FFFFFF",
                },
                {
                    "type": "text",
                    "text": "依美債殖利率曲線與避險訊號調整久期",
                    "size": "xxs",
                    "color": "#CBD5E1",
                    "margin": "xs",
                },
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "14px",
            "contents": body_contents,
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "10px",
            "backgroundColor": COLOR_BG_SOFT,
            "contents": [
                {
                    "type": "text",
                    "text": "總經債券分析師與投資長彙整  (3/4)",
                    "size": "xxs",
                    "color": COLOR_TEXT_MUTED,
                    "align": "center",
                }
            ],
        },
    }


def _build_risk_bubble(
    flex_data: Dict[str, Any],
    report_url: str,
) -> Dict[str, Any]:
    risk_level = _safe_text(flex_data.get("risk_level"), "中")
    badge_bg, badge_fg = _risk_badge_style(risk_level)
    alerts: List[str] = (flex_data.get("risk_alerts") or [])[:4]

    body_contents: List[Dict[str, Any]] = [
        {
            "type": "box",
            "layout": "horizontal",
            "backgroundColor": COLOR_BG_SOFT,
            "cornerRadius": "8px",
            "paddingAll": "10px",
            "borderColor": COLOR_BORDER,
            "borderWidth": "light",
            "alignItems": "center",
            "contents": [
                {
                    "type": "text",
                    "text": "本次綜合風險燈號",
                    "size": "xs",
                    "weight": "bold",
                    "color": COLOR_TEXT_SUB,
                    "flex": 1,
                },
                {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": badge_bg,
                    "cornerRadius": "10px",
                    "paddingStart": "10px",
                    "paddingEnd": "10px",
                    "paddingTop": "3px",
                    "paddingBottom": "3px",
                    "contents": [
                        {
                            "type": "text",
                            "text": risk_level,
                            "size": "xs",
                            "weight": "bold",
                            "color": badge_fg,
                        }
                    ],
                },
            ],
        },
        {
            "type": "text",
            "text": "反方審查與核心警戒紅線",
            "size": "xs",
            "weight": "bold",
            "color": COLOR_TEXT_MUTED,
            "margin": "md",
        },
    ]

    if alerts:
        for i, alert_text in enumerate(alerts, 1):
            body_contents.append(_bullet_item(f"{i}.", alert_text, "#991B1B"))
    else:
        body_contents.append({"type": "text", "text": "請嚴格控管單一族群持股比重與停損紀律。", "size": "xs", "color": COLOR_TEXT_SUB, "margin": "xs", "wrap": True})

    body_contents.append({"type": "separator", "margin": "lg", "color": COLOR_BORDER})
    body_contents.append(
        {
            "type": "text",
            "text": "免責聲明：本內容為 AI 系統整理公開行情與新聞之研究資訊，僅供參考，不構成任何投資買賣建議。",
            "size": "xxs",
            "color": COLOR_TEXT_MUTED,
            "wrap": True,
            "margin": "md",
        }
    )

    return {
        "type": "bubble",
        "size": "mega",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": COLOR_RISK_DARK,
            "paddingAll": "14px",
            "contents": [
                {
                    "type": "text",
                    "text": "風控審查與警戒紅線",
                    "size": "md",
                    "weight": "bold",
                    "color": "#FFFFFF",
                },
                {
                    "type": "text",
                    "text": "反方視角檢視過熱、估值與宏觀矛盾風險",
                    "size": "xxs",
                    "color": "#F1D5DC",
                    "margin": "xs",
                },
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "paddingAll": "14px",
            "contents": body_contents,
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "spacing": "xs",
            "paddingAll": "12px",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": COLOR_NAVY,
                    "height": "sm",
                    "action": {
                        "type": "uri",
                        "label": "檢視 GitHub 完整會議紀錄",
                        "uri": report_url,
                    },
                },
                {
                    "type": "text",
                    "text": "AI投資團隊  (4/4)",
                    "size": "xxs",
                    "color": COLOR_TEXT_MUTED,
                    "align": "center",
                    "margin": "xs",
                },
            ],
        },
    }


def build_investment_flex_message(
    flex_data: Dict[str, Any],
    metrics_map: Dict[str, AssetMetrics],
    date_str: str,
    session_short: str,
    report_url: str = DEFAULT_REPORT_URL,
) -> Dict[str, Any]:
    """組裝完整 LINE Flex Message 物件（4 頁 Carousel，單則推播）。"""
    risk_level = _safe_text(flex_data.get("risk_level"), "中")
    headline = _safe_text(flex_data.get("headline"), "台股、美股與債券最新研究彙整")
    alt_text = f"AI投資團隊｜{date_str} {session_short}（風險：{risk_level}）{headline}"
    if len(alt_text) > 390:
        alt_text = alt_text[:387] + "..."

    carousel = {
        "type": "carousel",
        "contents": [
            _build_overview_bubble(flex_data, metrics_map, date_str, session_short),
            _build_equities_bubble(flex_data, metrics_map),
            _build_bonds_bubble(flex_data, metrics_map),
            _build_risk_bubble(flex_data, report_url),
        ],
    }

    return {
        "type": "flex",
        "altText": alt_text,
        "contents": carousel,
    }
