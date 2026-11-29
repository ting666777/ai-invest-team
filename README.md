# AI投資團隊（雲端自動排程版）

部署於 **GitHub Actions** 的 5 人多代理人投資研究系統，電腦關機仍會依排程自動運行，於台灣時間平日 **07:30（早報）** 與 **14:30（午報）** 彙整台股、美股與債券行情並推播至 LINE。

## 團隊分工架構（穩健成長策略）

1. **台股研究員**：分析加權指數、權值龍頭股（台積電、鴻海、聯發科、台達電、金控、中華電）與核心 ETF（0050、006208、0056、00878），並結合費半、台積電 ADR 與台幣匯率判讀。
2. **美股研究員**：分析 S&P 500、Nasdaq、費半、VIX 恐慌指數、大型科技／醫療龍頭與 VOO／QQQ／SMH。
3. **總經與債券分析師**：追蹤美國 10 年／30 年／短債殖利率、TLT／IEF／SHY／BND／LQD／00679B、美元指數與黃金，判斷利率風向與股債配置節奏。
4. **風控審查員（反方視角）**：專門檢視前三位研究員的樂觀觀點，檢查過熱（RSI）、均線負乖離、集中度與宏觀矛盾，給予整體風險等級。
5. **投資長（CIO）**：彙整全員報告，輸出精簡無多餘符號、以數據為本的完整報告（存於 `reports/`）與 LINE 手機推播精華。

> 免責聲明：本系統所有產出皆為公開行情與新聞資料整理，僅供研究參考，不構成投資建議。

## 專案結構

- `GEMINI.md`：專案規則（純淨精簡排版、無過多表情符號、修正後自動同步更新平台）。
- `config.py`：台股、台灣熱門 ETF（0050/006208/0056/00878/00919/00713/00881/00757 及台掛美債 ETF）、美股、債券觀察名單與新聞 RSS 設定。
- `data_collector.py`：Yahoo Finance 即時行情、技術指標與新聞抓取。
- `agents.py`：5 人 AI 研究團隊協作邏輯（預設使用 `gemini-4-hydrogen`，內建多模型容錯備援，輸出完整報告與 Flex 結構化資料）。
- `flex_builder.py`：LINE Flex Message 4 頁金融卡片建構器（市場總覽含 0050、台美股與 ETF 觀察、債券配置、風控紅線與免登入網頁按鈕，即時報價由 `metrics_map` 強制校準）。
- `web_report.py`：手機版完整報告網頁產生器（產出 `docs/index.html` 供 GitHub Pages 免登入檢視，含台灣 ETF 總覽表與股市判讀指南）。
- `notifier.py`：LINE Messaging API 推播模組（支援 Flex Message 與純文字備援；單次執行僅發 1 則，月用量約 44 則／免費額度 200 則）。
- `main.py`：主程式入口與報告存檔。
- `.github/workflows/invest_team.yml`：GitHub Actions 雲端定時排程與手動觸發工作流。

## 手機版完整報告網頁（免登入）

- 網址：https://ting666777.github.io/ai-invest-team/

## 本機常用指令

```powershell
# 只測試行情與新聞抓取（不消耗 API 與 LINE 額度）
.\.venv\Scripts\python.exe main.py --data-only

# 執行完整 5 人團隊分析並存檔，不發送 LINE
.\.venv\Scripts\python.exe main.py --dry-run

# 執行完整分析並實際推播 LINE
.\.venv\Scripts\python.exe main.py
```

## 雲端 Secrets 需求（GitHub Repository Secrets）

- `GEMINI_API_KEY`：Google AI Studio Gemini API Key
- `LINE_CHANNEL_ACCESS_TOKEN`：LINE Messaging API Channel access token
- `LINE_USER_ID`：接收推播的 LINE User ID
