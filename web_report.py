"""AI投資團隊 — 手機版完整報告網頁產生器（GitHub Pages）。

每次執行自動產出：
- docs/index.html（最新完整報告，免登入一鍵秒開）
- docs/archive/YYYY-MM-DD_<session>.html（歷史封存報告）
- docs/.nojekyll（確保 GitHub Pages 原樣快速靜態提供）

設計原則：零多餘表情符號、專業金融排版、台灣看盤紅漲綠跌配色、內建台灣 ETF 專區與股市判讀小抄。
"""

from __future__ import annotations

import html
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from agents import TeamReport
from config import TW_ETF_DISPLAY_ORDER
from data_collector import AssetMetrics

logger = logging.getLogger(__name__)

DOCS_DIR = Path(__file__).resolve().parent / "docs"
ARCHIVE_DIR = DOCS_DIR / "archive"


def _esc(val: Any, fallback: str = "-") -> str:
    s = str(val).strip() if val is not None else ""
    return html.escape(s if s else fallback)


def _fmt_pct(val: float | None) -> str:
    if val is None:
        return "-"
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.2f}%"


def _pct_class(val: float | None) -> str:
    if val is None or abs(val) < 0.005:
        return "flat"
    return "up" if val > 0 else "down"


def _risk_badge_class(risk_level: str) -> str:
    lv = risk_level.strip()
    if "高" in lv and "中" not in lv:
        return "risk-high"
    if "中偏高" in lv or "偏高" in lv:
        return "risk-med-high"
    if "中" in lv:
        return "risk-med"
    return "risk-low"


def _inline_md(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    return escaped


def _markdown_to_html(md_text: str) -> str:
    """輕量級安全 Markdown 轉 HTML，支援標題、條列、編號清單、引用與段落。"""
    lines = md_text.splitlines()
    out: List[str] = []
    in_ul = False
    in_ol = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        line = raw.strip()
        if not line:
            close_lists()
            continue
        if line in ("---", "***"):
            close_lists()
            out.append("<hr>")
            continue
        if line.startswith("#### "):
            close_lists()
            out.append(f"<h5>{_inline_md(line[5:])}</h5>")
            continue
        if line.startswith("### "):
            close_lists()
            out.append(f"<h4>{_inline_md(line[4:])}</h4>")
            continue
        if line.startswith("## "):
            close_lists()
            out.append(f"<h3>{_inline_md(line[3:])}</h3>")
            continue
        if line.startswith("> "):
            close_lists()
            out.append(f"<blockquote>{_inline_md(line[2:])}</blockquote>")
            continue

        ul_match = re.match(r"^[-*]\s+(.+)$", line)
        if ul_match:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline_md(ul_match.group(1))}</li>")
            continue

        ol_match = re.match(r"^\d+\.\s+(.+)$", line)
        if ol_match:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(ol_match.group(1))}</li>")
            continue

        close_lists()
        out.append(f"<p>{_inline_md(line)}</p>")

    close_lists()
    return "\n".join(out)


def _render_kpi_grid(metrics_map: Dict[str, AssetMetrics]) -> str:
    items = [
        ("台灣加權", "^TWII", False),
        ("0050 元大台灣50", "0050.TW", False),
        ("S&P 500", "^GSPC", False),
        ("費城半導體", "^SOX", False),
        ("10年期美債", "^TNX", True),
        ("VIX 恐慌指數", "^VIX", False),
        ("美元 / 台幣", "TWD=X", False),
        ("00679B 美債20年", "00679B.TWO", False),
    ]
    tiles: List[str] = []
    for label, sym, is_yield in items:
        m = metrics_map.get(sym)
        if m is None:
            price_str, chg_str, cls = "-", "-", "flat"
        else:
            price_str = f"{m.price:.2f}%" if is_yield else f"{m.price:,.2f}"
            chg_str = _fmt_pct(m.change_1d_pct)
            cls = _pct_class(m.change_1d_pct)
        tiles.append(
            f"""<div class="kpi-tile">
              <div class="kpi-label">{_esc(label)}</div>
              <div class="kpi-price">{price_str}</div>
              <div class="kpi-chg {cls}">{chg_str}</div>
            </div>"""
        )
    return "\n".join(tiles)


def _render_pick_group(title: str, picks: List[Dict[str, Any]], metrics_map: Dict[str, AssetMetrics]) -> str:
    cards: List[str] = []
    for p in picks[:2]:
        sym = str(p.get("symbol", "")).strip().upper()
        m = metrics_map.get(sym)
        name = _esc(p.get("name"), m.name if m else sym)
        tag = _esc(p.get("tag"), "觀察標的")
        reason = _esc(p.get("reason"))
        alert = _esc(p.get("alert"))

        if m is not None:
            price_html = f'<span class="pick-price">{m.price:,.2f}</span>'
            chg_html = f'<span class="pick-chg {_pct_class(m.change_1d_pct)}">{_fmt_pct(m.change_1d_pct)}</span>'
            sub = (
                f"5日 {_fmt_pct(m.change_5d_pct)} / 20日 {_fmt_pct(m.change_20d_pct)} / "
                f"月線 {_fmt_pct(m.ma20_diff_pct)} / RSI {m.rsi14 if m.rsi14 is not None else '-'}"
            )
        else:
            price_html = '<span class="pick-price">-</span>'
            chg_html = ""
            sub = "-"

        cards.append(
            f"""<div class="pick-card">
              <div class="pick-top">
                <div class="pick-title">{_esc(sym)} {name}</div>
                <span class="pill">{tag}</span>
              </div>
              <div class="pick-nums">{price_html}{chg_html}</div>
              <div class="pick-sub">{_esc(sub)}</div>
              <div class="pick-reason">{reason}</div>
              <div class="pick-alert">警戒條件：{alert}</div>
            </div>"""
        )

    inner = "\n".join(cards) if cards else '<p class="muted">本期暫無觀察標的</p>'
    return f'<div class="group-block"><div class="group-title">{_esc(title)}</div>{inner}</div>'


def _render_tw_etf_table(metrics_map: Dict[str, AssetMetrics]) -> str:
    rows: List[str] = []
    for sym, name, etf_type in TW_ETF_DISPLAY_ORDER:
        m = metrics_map.get(sym)
        if m is None:
            continue
        code_short = sym.split(".")[0]
        rows.append(
            f"""<tr>
              <td><strong>{_esc(code_short)}</strong><div class="td-sub">{_esc(name)}</div></td>
              <td><span class="type-tag">{_esc(etf_type)}</span></td>
              <td class="num">{m.price:,.2f}</td>
              <td class="num {_pct_class(m.change_1d_pct)}">{_fmt_pct(m.change_1d_pct)}</td>
              <td class="num {_pct_class(m.change_20d_pct)}">{_fmt_pct(m.change_20d_pct)}</td>
              <td class="num {_pct_class(m.ma20_diff_pct)}">{_fmt_pct(m.ma20_diff_pct)}</td>
              <td class="num">{m.rsi14 if m.rsi14 is not None else '-'}</td>
            </tr>"""
        )
    return "\n".join(rows)


def _render_archive_links(current_filename: str, is_archive_page: bool) -> str:
    if not ARCHIVE_DIR.exists():
        return ""
    files = sorted(ARCHIVE_DIR.glob("*.html"), reverse=True)[:10]
    if not files:
        return ""
    prefix = "" if is_archive_page else "archive/"
    links: List[str] = []
    for f in files:
        label = f.stem.replace("_morning", " 早報").replace("_afternoon", " 午報")
        active = ' class="active-link"' if f.name == current_filename else ""
        links.append(f'<a href="{prefix}{f.name}"{active}>{_esc(label)}</a>')
    return '<div class="archive-links">' + "".join(links) + "</div>"


def _build_html_document(
    now_tw: datetime,
    session_short: str,
    session_label: str,
    market_data: Dict[str, Any],
    report: TeamReport,
    archive_filename: str,
    is_archive_page: bool = False,
) -> str:
    date_str = now_tw.strftime("%Y-%m-%d")
    time_str = now_tw.strftime("%Y-%m-%d %H:%M")
    flex_data = report.flex_data or {}
    metrics_map: Dict[str, AssetMetrics] = market_data.get("metrics_map", {})

    risk_level = str(flex_data.get("risk_level") or "中")
    risk_cls = _risk_badge_class(risk_level)
    headline = _esc(flex_data.get("headline"), "台股、美股與債券跨市場即時研究總覽")
    brief = flex_data.get("market_brief") or {}

    alloc_items = "".join(f"<li>{_esc(x)}</li>" for x in (flex_data.get("allocation_notes") or []))
    risk_items = "".join(f"<li>{_esc(x)}</li>" for x in (flex_data.get("risk_alerts") or []))

    back_link = (
        '<a class="back-top" href="../index.html">返回最新一期報告</a>' if is_archive_page else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI投資團隊｜{date_str} {session_short}</title>
  <style>
    :root {{
      --navy: #0f172a;
      --slate: #1e293b;
      --bg: #f1f5f9;
      --card: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --sub: #475569;
      --muted: #64748b;
      --up: #dc2626;
      --down: #15803d;
      --flat: #475569;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.65;
      -webkit-font-smoothing: antialiased;
    }}
    .topbar {{
      background: var(--navy);
      color: #fff;
      padding: 18px 16px 16px;
    }}
    .topbar-inner {{
      max-width: 760px;
      margin: 0 auto;
    }}
    .brand-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}
    .brand {{
      font-size: 20px;
      font-weight: 700;
      letter-spacing: 0.5px;
    }}
    .risk-badge {{
      font-size: 12px;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      color: #fff;
      white-space: nowrap;
    }}
    .risk-low {{ background: #15803d; }}
    .risk-med {{ background: #d97706; }}
    .risk-med-high {{ background: #ea580c; }}
    .risk-high {{ background: #dc2626; }}
    .meta {{
      font-size: 12px;
      color: #cbd5e1;
      margin-top: 6px;
    }}
    .headline {{
      margin-top: 10px;
      font-size: 14px;
      font-weight: 600;
      color: #f8fafc;
      background: rgba(255,255,255,0.08);
      padding: 10px 12px;
      border-radius: 8px;
      border-left: 3px solid #38bdf8;
    }}
    .container {{
      max-width: 760px;
      margin: 0 auto;
      padding: 14px 12px 40px;
    }}
    .section {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
      margin-bottom: 14px;
    }}
    .section-title {{
      font-size: 15px;
      font-weight: 700;
      color: var(--navy);
      margin: 0 0 12px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--border);
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
    }}
    @media (min-width: 560px) {{
      .kpi-grid {{ grid-template-columns: repeat(4, 1fr); }}
    }}
    .kpi-tile {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
    }}
    .kpi-label {{ font-size: 11px; color: var(--muted); font-weight: 600; }}
    .kpi-price {{ font-size: 16px; font-weight: 700; margin-top: 2px; }}
    .kpi-chg {{ font-size: 12px; font-weight: 700; margin-top: 2px; }}
    .up {{ color: var(--up); }}
    .down {{ color: var(--down); }}
    .flat {{ color: var(--flat); }}
    .brief-list {{ display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }}
    .brief-item {{
      display: flex;
      gap: 8px;
      align-items: flex-start;
      font-size: 13px;
    }}
    .brief-tag {{
      flex: 0 0 46px;
      text-align: center;
      background: #e2e8f0;
      color: var(--navy);
      font-size: 11px;
      font-weight: 700;
      padding: 2px 4px;
      border-radius: 4px;
      margin-top: 2px;
    }}
    .group-block {{ margin-bottom: 14px; }}
    .group-block:last-child {{ margin-bottom: 0; }}
    .group-title {{
      font-size: 12px;
      font-weight: 700;
      color: var(--muted);
      margin-bottom: 8px;
      text-transform: uppercase;
    }}
    .pick-card {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      margin-bottom: 8px;
    }}
    .pick-card:last-child {{ margin-bottom: 0; }}
    .pick-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}
    .pick-title {{ font-size: 14px; font-weight: 700; }}
    .pill {{
      font-size: 11px;
      font-weight: 700;
      background: #e2e8f0;
      color: var(--sub);
      padding: 2px 8px;
      border-radius: 4px;
      white-space: nowrap;
    }}
    .pick-nums {{ margin-top: 4px; display: flex; align-items: baseline; gap: 8px; }}
    .pick-price {{ font-size: 17px; font-weight: 700; }}
    .pick-chg {{ font-size: 13px; font-weight: 700; }}
    .pick-sub {{ font-size: 11px; color: var(--muted); margin-top: 2px; }}
    .pick-reason {{ font-size: 13px; margin-top: 8px; color: var(--text); }}
    .pick-alert {{
      font-size: 12px;
      color: #b45309;
      background: #fffbeb;
      border: 1px solid #fde68a;
      border-radius: 6px;
      padding: 6px 8px;
      margin-top: 8px;
    }}
    .table-wrap {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; min-width: 480px; }}
    th, td {{ padding: 8px 6px; border-bottom: 1px solid var(--border); text-align: left; }}
    th {{ color: var(--muted); font-weight: 700; background: #f8fafc; font-size: 11px; }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .td-sub {{ font-size: 11px; color: var(--muted); }}
    .type-tag {{
      display: inline-block;
      font-size: 10px;
      background: #e2e8f0;
      color: var(--sub);
      padding: 2px 6px;
      border-radius: 4px;
      white-space: nowrap;
    }}
    .md-body h3 {{ font-size: 15px; margin: 16px 0 8px; color: var(--navy); }}
    .md-body h4 {{ font-size: 14px; margin: 14px 0 6px; color: var(--slate); }}
    .md-body h5 {{ font-size: 13px; margin: 10px 0 4px; color: var(--sub); }}
    .md-body p {{ font-size: 13px; margin: 6px 0; }}
    .md-body ul, .md-body ol {{ padding-left: 18px; margin: 6px 0; font-size: 13px; }}
    .md-body li {{ margin-bottom: 5px; }}
    .md-body code {{
      background: #f1f5f9;
      padding: 1px 4px;
      border-radius: 4px;
      font-size: 12px;
    }}
    .md-body blockquote {{
      margin: 8px 0;
      padding: 8px 12px;
      border-left: 3px solid #94a3b8;
      background: #f8fafc;
      color: var(--sub);
      font-size: 12px;
    }}
    details {{
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      margin-bottom: 8px;
      background: #f8fafc;
    }}
    details:last-child {{ margin-bottom: 0; }}
    summary {{
      font-size: 13px;
      font-weight: 700;
      color: var(--navy);
      cursor: pointer;
    }}
    details[open] summary {{ margin-bottom: 10px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }}
    .guide-grid {{ display: flex; flex-direction: column; gap: 8px; font-size: 13px; }}
    .guide-card {{
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
    }}
    .guide-card strong {{ color: var(--navy); }}
    .archive-links {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .archive-links a {{
      font-size: 12px;
      color: var(--slate);
      background: #f8fafc;
      border: 1px solid var(--border);
      padding: 5px 10px;
      border-radius: 6px;
      text-decoration: none;
    }}
    .archive-links a.active-link {{
      background: var(--navy);
      color: #fff;
      border-color: var(--navy);
    }}
    .back-top {{
      display: inline-block;
      margin-bottom: 10px;
      font-size: 12px;
      color: #38bdf8;
      text-decoration: none;
    }}
    .footer-note {{
      text-align: center;
      font-size: 11px;
      color: var(--muted);
      margin-top: 18px;
      padding: 0 8px;
    }}
    .muted {{ color: var(--muted); font-size: 12px; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      {back_link}
      <div class="brand-row">
        <div class="brand">AI投資團隊</div>
        <div class="risk-badge {risk_cls}">風險等級：{_esc(risk_level)}</div>
      </div>
      <div class="meta">{date_str}｜{_esc(session_label)}｜更新時間：{time_str}（台灣時間）</div>
      <div class="headline">{headline}</div>
    </div>
  </header>

  <main class="container">
    <section class="section">
      <h2 class="section-title">市場即時儀表板（紅漲綠跌）</h2>
      <div class="kpi-grid">
        {_render_kpi_grid(metrics_map)}
      </div>
      <div class="brief-list">
        <div class="brief-item"><span class="brief-tag">台股</span><div>{_esc(brief.get("tw"))}</div></div>
        <div class="brief-item"><span class="brief-tag">美股</span><div>{_esc(brief.get("us"))}</div></div>
        <div class="brief-item"><span class="brief-tag">總經</span><div>{_esc(brief.get("macro"))}</div></div>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">相對樂觀觀察名單（即時報價校準）</h2>
      {_render_pick_group("台股與台灣 ETF", flex_data.get("tw_picks") or [], metrics_map)}
      {_render_pick_group("美股龍頭與 ETF", flex_data.get("us_picks") or [], metrics_map)}
      {_render_pick_group("債券防禦配置", flex_data.get("bond_picks") or [], metrics_map)}
    </section>

    <section class="section">
      <h2 class="section-title">台灣熱門 ETF 即時總覽（含 0050 / 高息 / 美債）</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>代號 / 名稱</th>
              <th>類型</th>
              <th class="num">最新價</th>
              <th class="num">日漲跌</th>
              <th class="num">20日</th>
              <th class="num">月線乖離</th>
              <th class="num">RSI14</th>
            </tr>
          </thead>
          <tbody>
            {_render_tw_etf_table(metrics_map)}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">配置節奏與風控紅線</h2>
      <div class="md-body">
        <h4>穩健成長配置節奏</h4>
        <ul>{alloc_items or "<li>請參閱下方投資長完整報告。</li>"}</ul>
        <h4>風控審查核心警戒</h4>
        <ul>{risk_items or "<li>嚴控單一族群比重並遵守分批紀律。</li>"}</ul>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">投資長（CIO）完整綜合報告</h2>
      <div class="md-body">
        {_markdown_to_html(report.cio_full_report)}
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">4 位研究員原始會議紀錄（點擊展開）</h2>
      <details>
        <summary>1. 台股研究員（含台灣 ETF 專題評估）</summary>
        <div class="md-body">{_markdown_to_html(report.tw_analysis)}</div>
      </details>
      <details>
        <summary>2. 美股研究員</summary>
        <div class="md-body">{_markdown_to_html(report.us_analysis)}</div>
      </details>
      <details>
        <summary>3. 總經與債券分析師</summary>
        <div class="md-body">{_markdown_to_html(report.macro_bond_analysis)}</div>
      </details>
      <details>
        <summary>4. 風控與反方審查員</summary>
        <div class="md-body">{_markdown_to_html(report.risk_review)}</div>
      </details>
    </section>

    <section class="section">
      <h2 class="section-title">快速教學：如何看懂報告指標與判斷股市走向</h2>
      <details>
        <summary>展開查看 30 秒實戰判讀小抄</summary>
        <div class="guide-grid">
          <div class="guide-card">
            <strong>第一步：看總體風向（決定進攻或防守）</strong><br>
            - 10年期美債殖利率（^TNX）：快速飆升代表借錢變貴，對科技股估值形成壓力；緩降則對股市與長債有利。<br>
            - VIX 恐慌指數：20 以下偏向安穩；20～25 震盪警戒；突破 25～30 代表市場恐慌加劇，應降風險部位。<br>
            - 美元／台幣（TWD=X）：數值上升代表台幣貶值、外資匯出，台股權值股容易承壓；數值下降代表資金回流。
          </div>
          <div class="guide-card">
            <strong>第二步：看均線乖離（判斷是多頭、反彈還是空頭）</strong><br>
            - 月線乖離（MA20）代表近 1 個月投資人平均成本；季線乖離（MA60）代表生命線。<br>
            - 正乖離（+）：價格站上均線，趨勢偏強；負乖離（-）：價格在均線下方，上方有套牢解套賣壓。<br>
            - 若「日漲但月季線皆為負乖離」，屬於跌深反彈而非確定翻多，切忌重押追高。
          </div>
          <div class="guide-card">
            <strong>第三步：看量比（驗證漲跌是不是真的）</strong><br>
            - 量比 = 今日成交量 / 過去 20 日均量。<br>
            - 上漲且量比大於 1.0x（放量上攻）：買盤真實進場，續航力較高。<br>
            - 上漲但量比小於 0.8x（量縮反彈）：追價意願不足，反彈到月季線附近容易遇壓拉回。
          </div>
          <div class="guide-card">
            <strong>第四步：看 RSI14（避免追在最高點）</strong><br>
            - 50～65：健康多頭動能區，最適合穩健成長分批佈局。<br>
            - 超過 70：短線過熱，隨時可能獲利了結拉回，不建議追高。<br>
            - 低於 30：短線超跌，可能出現反彈，但需等量能放大與止跌再分批進場，不空手接刀。
          </div>
        </div>
      </details>
    </section>

    <section class="section">
      <h2 class="section-title">近期歷史報告</h2>
      {_render_archive_links(archive_filename, is_archive_page) or '<p class="muted">目前為最新一期報告。</p>'}
    </section>

    <div class="footer-note">
      AI投資團隊自動產出（資料涵蓋：{_esc(market_data.get("stats"))}）<br>
      免責聲明：本頁面所有內容皆為 AI 自動蒐集公開行情與新聞整理而成，僅供投資研究參考，不構成任何買賣建議。
    </div>
  </main>
</body>
</html>
"""


def generate_web_report(
    now_tw: datetime,
    session_key: str,
    session_short: str,
    session_label: str,
    market_data: Dict[str, Any],
    report: TeamReport,
) -> Path:
    """產出 docs/index.html 與歷史封存頁，供 GitHub Pages 免登入手機直接檢視。"""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    date_str = now_tw.strftime("%Y-%m-%d")
    archive_filename = f"{date_str}_{session_key}.html"
    archive_path = ARCHIVE_DIR / archive_filename

    # 先寫入本次封存頁占位，確保歷史連結列表包含本期
    archive_html = _build_html_document(
        now_tw=now_tw,
        session_short=session_short,
        session_label=session_label,
        market_data=market_data,
        report=report,
        archive_filename=archive_filename,
        is_archive_page=True,
    )
    archive_path.write_text(archive_html, encoding="utf-8")

    # 重新渲染含最新歷史連結的封存頁與首頁
    archive_html = _build_html_document(
        now_tw=now_tw,
        session_short=session_short,
        session_label=session_label,
        market_data=market_data,
        report=report,
        archive_filename=archive_filename,
        is_archive_page=True,
    )
    archive_path.write_text(archive_html, encoding="utf-8")

    index_html = _build_html_document(
        now_tw=now_tw,
        session_short=session_short,
        session_label=session_label,
        market_data=market_data,
        report=report,
        archive_filename=archive_filename,
        is_archive_page=False,
    )
    index_path = DOCS_DIR / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    logger.info("已產生手機版網頁報告：%s（與封存頁 %s）", index_path, archive_path)
    return index_path
