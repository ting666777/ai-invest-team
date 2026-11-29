"""即時行情與財經新聞資料蒐集模組。

使用免費的 Yahoo Finance (yfinance) 與 Google News RSS，
計算技術指標（日漲跌、5日/20日動能、月線/季線乖離率、14日 RSI、量能比），
提供給各個 AI 研究員真實且最新的數據，避免 AI 憑空捏造股價。
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import requests
import yfinance as yf

from config import MACRO_BOND_WATCHLIST, NEWS_FEEDS, TW_WATCHLIST, US_WATCHLIST

logger = logging.getLogger(__name__)


@dataclass
class AssetMetrics:
    symbol: str
    name: str
    category: str
    price: float
    change_1d_pct: float
    change_5d_pct: float | None
    change_20d_pct: float | None
    ma20_diff_pct: float | None
    ma60_diff_pct: float | None
    rsi14: float | None
    vol_ratio: float | None
    last_date: str


def _calc_rsi(closes: List[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    recent = deltas[-period:]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def _fetch_single_symbol(symbol: str, name: str, category: str) -> AssetMetrics | None:
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="4mo", auto_adjust=True)
        if hist is None or hist.empty or len(hist) < 2:
            logger.warning("No sufficient history for %s (%s)", symbol, name)
            return None

        closes = [float(x) for x in hist["Close"].dropna().tolist()]
        volumes = [float(x) for x in hist["Volume"].dropna().tolist()] if "Volume" in hist else []
        if len(closes) < 2:
            return None

        price = closes[-1]
        prev_close = closes[-2]
        change_1d = ((price - prev_close) / prev_close) * 100.0 if prev_close else 0.0

        change_5d = (
            ((price - closes[-6]) / closes[-6]) * 100.0
            if len(closes) >= 6 and closes[-6]
            else None
        )
        change_20d = (
            ((price - closes[-21]) / closes[-21]) * 100.0
            if len(closes) >= 21 and closes[-21]
            else None
        )

        ma20 = sum(closes[-20:]) / 20.0 if len(closes) >= 20 else None
        ma60 = sum(closes[-60:]) / 60.0 if len(closes) >= 60 else None
        ma20_diff = ((price - ma20) / ma20) * 100.0 if ma20 else None
        ma60_diff = ((price - ma60) / ma60) * 100.0 if ma60 else None

        rsi14 = _calc_rsi(closes, 14)

        vol_ratio = None
        if len(volumes) >= 21 and volumes[-1] > 0:
            avg_vol_20 = sum(volumes[-21:-1]) / 20.0
            if avg_vol_20 > 0:
                vol_ratio = round(volumes[-1] / avg_vol_20, 2)

        last_date = hist.index[-1].strftime("%Y-%m-%d")

        return AssetMetrics(
            symbol=symbol,
            name=name,
            category=category,
            price=round(price, 2),
            change_1d_pct=round(change_1d, 2),
            change_5d_pct=round(change_5d, 2) if change_5d is not None else None,
            change_20d_pct=round(change_20d, 2) if change_20d is not None else None,
            ma20_diff_pct=round(ma20_diff, 2) if ma20_diff is not None else None,
            ma60_diff_pct=round(ma60_diff, 2) if ma60_diff is not None else None,
            rsi14=rsi14,
            vol_ratio=vol_ratio,
            last_date=last_date,
        )
    except Exception as exc:
        logger.warning("Failed fetching %s (%s): %s", symbol, name, exc)
        return None


def _fetch_watchlist_group(watchlist: Dict[str, List[Tuple[str, str]]]) -> List[AssetMetrics]:
    tasks: List[Tuple[str, str, str]] = []
    for category, items in watchlist.items():
        for symbol, name in items:
            tasks.append((symbol, name, category))

    results: List[AssetMetrics] = []
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [
            executor.submit(_fetch_single_symbol, sym, name, cat)
            for sym, name, cat in tasks
        ]
        for fut in futures:
            item = fut.result()
            if item is not None:
                results.append(item)
    return results


def _fetch_rss_headlines(urls: List[str], limit_per_feed: int = 6) -> List[str]:
    headlines: List[str] = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AIInvestTeam/1.0)"}

    for url in urls:
        try:
            resp = requests.get(url, headers=headers, timeout=12)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            count = 0
            for item in root.findall(".//item"):
                title_el = item.find("title")
                pub_el = item.find("pubDate")
                if title_el is None or not title_el.text:
                    continue
                title = title_el.text.strip()
                if title in seen:
                    continue
                seen.add(title)
                pub = f" ({pub_el.text.strip()[:16]})" if pub_el is not None and pub_el.text else ""
                headlines.append(f"- {title}{pub}")
                count += 1
                if count >= limit_per_feed:
                    break
        except Exception as exc:
            logger.warning("Failed fetching RSS %s: %s", url, exc)

    return headlines


def _format_metrics_table(metrics: List[AssetMetrics]) -> str:
    if not metrics:
        return "（暫無行情資料）"

    lines = [
        "| 分類 | 代號 | 名稱 | 最新價 | 日漲跌 | 5日 | 20日 | 月線乖離 | 季線乖離 | RSI14 | 量比 | 資料日 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]

    def fmt(val: float | None, suffix: str = "%") -> str:
        if val is None:
            return "-"
        sign = "+" if val > 0 and suffix == "%" else ""
        return f"{sign}{val:.2f}{suffix}"

    for m in metrics:
        lines.append(
            f"| {m.category} | `{m.symbol}` | {m.name} | {m.price:.2f} | "
            f"{fmt(m.change_1d_pct)} | {fmt(m.change_5d_pct)} | {fmt(m.change_20d_pct)} | "
            f"{fmt(m.ma20_diff_pct)} | {fmt(m.ma60_diff_pct)} | "
            f"{m.rsi14 if m.rsi14 is not None else '-'} | "
            f"{f'{m.vol_ratio:.2f}x' if m.vol_ratio is not None else '-'} | {m.last_date} |"
        )
    return "\n".join(lines)


def collect_all_market_data() -> Dict[str, Any]:
    """平行抓取台股、美股、債券與新聞，回傳給各研究員的結構化文字資料包與原始指標對照表。"""
    logger.info("開始蒐集台股、美股、債券即時行情與財經新聞...")

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_tw = pool.submit(_fetch_watchlist_group, TW_WATCHLIST)
        f_us = pool.submit(_fetch_watchlist_group, US_WATCHLIST)
        f_mb = pool.submit(_fetch_watchlist_group, MACRO_BOND_WATCHLIST)
        f_news_tw = pool.submit(_fetch_rss_headlines, NEWS_FEEDS["tw"], 6)
        f_news_us = pool.submit(_fetch_rss_headlines, NEWS_FEEDS["us"], 6)
        f_news_mb = pool.submit(_fetch_rss_headlines, NEWS_FEEDS["macro_bond"], 6)

        tw_metrics = f_tw.result()
        us_metrics = f_us.result()
        mb_metrics = f_mb.result()
        tw_news = f_news_tw.result()
        us_news = f_news_us.result()
        mb_news = f_news_mb.result()

    # 挑選跨市場連動參考（例如給台股研究員看 TSM ADR、費半與匯率）
    cross_for_tw = [
        m for m in (us_metrics + mb_metrics)
        if m.symbol in {"TSM", "^SOX", "^GSPC", "TWD=X", "^TNX"}
    ]

    tw_packet = (
        "### 台股行情與技術指標\n"
        + _format_metrics_table(tw_metrics)
        + "\n\n### 美股與匯率連動參考（供台股開盤/籌碼方向判斷）\n"
        + _format_metrics_table(cross_for_tw)
        + "\n\n### 最新台股財經新聞\n"
        + ("\n".join(tw_news) if tw_news else "（暫無新聞）")
    )

    us_packet = (
        "### 美股行情與技術指標\n"
        + _format_metrics_table(us_metrics)
        + "\n\n### 最新美股財經新聞\n"
        + ("\n".join(us_news) if us_news else "（暫無新聞）")
    )

    macro_bond_packet = (
        "### 美債殖利率、債券 ETF、匯率與黃金\n"
        + _format_metrics_table(mb_metrics)
        + "\n\n### 最新總經、聯準會與債券新聞\n"
        + ("\n".join(mb_news) if mb_news else "（暫無新聞）")
    )

    logger.info(
        "資料蒐集完成：台股 %d 檔、美股 %d 檔、總經/債券 %d 檔。",
        len(tw_metrics),
        len(us_metrics),
        len(mb_metrics),
    )

    metrics_map: Dict[str, AssetMetrics] = {
        m.symbol.upper(): m for m in (tw_metrics + us_metrics + mb_metrics)
    }

    return {
        "tw_packet": tw_packet,
        "us_packet": us_packet,
        "macro_bond_packet": macro_bond_packet,
        "metrics_map": metrics_map,
        "stats": f"台股 {len(tw_metrics)} 檔 / 美股 {len(us_metrics)} 檔 / 總經債券 {len(mb_metrics)} 檔",
    }
