"""投資專案團隊設定檔：觀察名單、新聞來源與投資風格設定。

你可以隨時自行增減下方的股票與 ETF 代號！
"""

INVESTMENT_STYLE = (
    "穩健成長（核心配置：大型龍頭股 + 市值/主題 ETF + 美國公債/投資等級債防禦；"
    "重視基本面、趨勢動能與風險報酬比，避免盲目追高小型投機股）"
)

# 1. 台股觀察名單（Yahoo Finance 代號：上市 .TW / 上櫃 .TWO）
TW_WATCHLIST = {
    "大盤指數": [
        ("^TWII", "台灣加權指數"),
    ],
    "核心權值與穩健成長龍頭": [
        ("2330.TW", "台積電"),
        ("2317.TW", "鴻海"),
        ("2454.TW", "聯發科"),
        ("2308.TW", "台達電"),
        ("2881.TW", "富邦金"),
        ("2882.TW", "國泰金"),
        ("2412.TW", "中華電"),
    ],
    "台股核心 ETF": [
        ("0050.TW", "元大台灣50"),
        ("006208.TW", "富邦台50"),
        ("0056.TW", "元大高股息"),
        ("00878.TW", "國泰永續高股息"),
    ],
}

# 2. 美股觀察名單
US_WATCHLIST = {
    "主要指數與市場情緒": [
        ("^GSPC", "S&P 500"),
        ("^IXIC", "Nasdaq 綜合指數"),
        ("^SOX", "費城半導體指數"),
        ("^VIX", "VIX 恐慌指數"),
    ],
    "大型科技與穩健成長龍頭": [
        ("NVDA", "NVIDIA"),
        ("MSFT", "Microsoft"),
        ("AAPL", "Apple"),
        ("GOOGL", "Alphabet (Google)"),
        ("AMZN", "Amazon"),
        ("META", "Meta"),
        ("TSM", "台積電 ADR"),
        ("BRK-B", "波克夏 B 股"),
        ("LLY", "禮來製藥"),
    ],
    "美股核心 ETF": [
        ("VOO", "Vanguard S&P 500 ETF"),
        ("QQQ", "Invesco Nasdaq 100 ETF"),
        ("SMH", "VanEck 半導體 ETF"),
    ],
}

# 3. 總經與債券觀察名單
MACRO_BOND_WATCHLIST = {
    "美國公債殖利率": [
        ("^TNX", "美國10年期公債殖利率(%)"),
        ("^TYX", "美國30年期公債殖利率(%)"),
        ("^IRX", "美國13週短債利率(%)"),
    ],
    "美債與投資級債 ETF": [
        ("TLT", "20年期以上美國公債 ETF"),
        ("IEF", "7-10年期美國公債 ETF"),
        ("SHY", "1-3年期美國短債 ETF"),
        ("BND", "美國總體債券市場 ETF"),
        ("LQD", "投資等級公司債 ETF"),
        ("00679B.TWO", "元大美債20年 ETF"),
    ],
    "匯率與避險資產": [
        ("TWD=X", "美元兌台幣匯率"),
        ("DX-Y.NYB", "美元指數 DXY"),
        ("GC=F", "黃金期貨"),
    ],
}

# 4. 免費財經新聞 RSS（不需 API Key）
NEWS_FEEDS = {
    "tw": [
        "https://news.google.com/rss/search?q=%E5%8F%B0%E8%82%A1+%E5%8F%B0%E7%A9%8D%E9%9B%BB+OR+%E5%8A%A0%E6%AC%8A%E6%8C%87%E6%95%B8+when:2d&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "https://news.google.com/rss/search?q=%E5%8F%B0%E8%82%A1+ETF+OR+%E6%B3%95%E4%BA%BA+OR+%E9%9B%BB%E5%AD%90%E8%82%A1+when:2d&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
    ],
    "us": [
        "https://news.google.com/rss/search?q=%E7%BE%8E%E8%82%A1+S%26P500+OR+Nvidia+OR+%E7%A7%91%E6%8A%80%E8%82%A1+when:2d&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "https://news.google.com/rss/search?q=US+stock+market+S%26P+500+Nasdaq+earnings+when:2d&hl=en-US&gl=US&ceid=US:en",
    ],
    "macro_bond": [
        "https://news.google.com/rss/search?q=%E7%BE%8E%E5%82%B5%E6%AE%96%E5%88%A9%E7%8E%87+OR+%E8%81%AF%E6%BA%96%E6%9C%83+OR+%E9%99%8D%E6%81%AF+when:3d&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
        "https://news.google.com/rss/search?q=Treasury+yield+Federal+Reserve+bond+market+inflation+when:3d&hl=en-US&gl=US&ceid=US:en",
    ],
}
