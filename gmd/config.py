"""Global Macro Desk - every rule threshold and list in one place.

All numbers are untested starting values (Nov 2026). Judge them in the Track Record
before trusting them, and change them here (the site's Readme tab explains them in words).
"""

TZ = "Asia/Kolkata"

# ---------------------------------------------------------------- market symbols (Yahoo)
MACRO = {
    # key: (yahoo symbol, label, unit)
    "spx":    ("^GSPC", "S&P 500", "pts"),
    "ndx":    ("^NDX", "Nasdaq 100", "pts"),
    "dji":    ("^DJI", "Dow Jones", "pts"),
    "rut":    ("^RUT", "Russell 2000", "pts"),
    "nifty":  ("^NSEI", "Nifty 50", "pts"),
    "bnf":    ("^NSEBANK", "Bank Nifty", "pts"),
    "vix":    ("^VIX", "US VIX", "pts"),
    "ivix":   ("^INDIAVIX", "India VIX", "pts"),
    "dxy":    ("DX-Y.NYB", "Dollar index (DXY)", "pts"),
    "usdinr": ("INR=X", "USD-INR", "₹"),
    "us10y":  ("^TNX", "US 10Y yield", "%"),
    "us5y":   ("^FVX", "US 5Y yield", "%"),
    "us30y":  ("^TYX", "US 30Y yield", "%"),
    "us3m":   ("^IRX", "US 3M bill", "%"),
    "us2y":   ("2YY=F", "US 2Y yield (futures)", "%"),
    "hyg":    ("HYG", "High-yield bond ETF (HYG)", "$"),
    "ief":    ("IEF", "7-10Y Treasury ETF (IEF)", "$"),
    "brent":  ("BZ=F", "Brent crude", "$"),
    "wti":    ("CL=F", "WTI crude", "$"),
    "gold":   ("GC=F", "Gold (COMEX)", "$/oz"),
    "silver": ("SI=F", "Silver (COMEX)", "$/oz"),
    "copper": ("HG=F", "Copper (COMEX)", "$/lb"),
    "btc":    ("BTC-USD", "Bitcoin", "$"),
    "eth":    ("ETH-USD", "Ether", "$"),
    "tlt":    ("TLT", "US 20Y+ bond ETF (TLT)", "$"),
}

# FRED series (free CSV, no key): id -> label
FRED = {
    "DGS10": "US 10Y yield", "DGS2": "US 2Y yield", "T10Y2Y": "10Y minus 2Y",
    "DFII10": "US 10Y real yield (TIPS)", "DFEDTARU": "Fed funds target (upper)",
    "DFF": "Fed funds effective", "BAMLH0A0HYM2": "US high-yield credit spread",
    "CPIAUCSL": "US CPI", "PCEPILFE": "US core PCE", "UNRATE": "US unemployment",
    "WALCL": "Fed balance sheet", "T10YIE": "10Y breakeven inflation",
    "INDIRLTLT01STM": "India 10Y yield (monthly, OECD)",
}

# India 10Y government bond yield: TradingView (daily, his choice 22 Nov 2026), FRED monthly as the backup
IN10Y_TV = "TVC:IN10Y"

# Central bank calendar (decision on the last day). Update each year.
FOMC = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09",
        "2027-07-28", "2027-09-15", "2027-11-17"]          # Oct 26-27 2027 = strategy only, no decision
RBI_MPC = ["2026-12-04", "2027-02-05"]

# ---------------------------------------------------------------- risk scores (-100..+100)
# weights of each part; parts with no data are left out and the rest re-weighted
GLOBAL_W = {"vix": 20, "credit": 15, "spx": 15, "dxy": 15, "yield": 10, "curve": 5, "cu_au": 10, "news": 10}
INDIA_W = {"nifty": 25, "ivix": 15, "inr": 15, "crude": 15, "fii": 15, "news": 15}
VIX_ZONES = [(14, 1.0), (18, 0.5), (22, 0.0), (28, -0.5), (999, -1.0)]
IVIX_ZONES = [(12, 1.0), (15, 0.5), (18, 0.0), (22, -0.5), (999, -1.0)]
DXY_FULL_PCT = 2.5          # 1-month DXY move that scores the full -1/+1
YIELD_FULL_BP = 40          # 1-month 10Y move (bp)
CREDIT_FULL_PP = 0.5        # 1-month HY spread move (percentage points)
CREDIT_PROXY_FULL_PCT = 3.0 # stand-in when FRED is down: 1-month HYG/IEF move
INR_FULL_PCT = 1.5          # 1-month USD-INR move
CRUDE_FULL_PCT = 12         # 1-month Brent move
CU_AU_FULL_PCT = 8          # 1-month copper/gold ratio move
FII_FULL_CR = 15000         # 5-session FII cash net (₹ crore)
REGIME_ZONES = [(-60, "Strong risk-off"), (-20, "Risk-off"), (20, "Neutral"), (60, "Risk-on"), (101, "Strong risk-on")]

# ---------------------------------------------------------------- money flow (Indian investor, INR terms)
FD_RATE = 6.5               # bank FD rate % a year (1-year, large bank) - edit when banks change rates
INDIA_CPI = 4.0             # India CPI % (edit after each MOSPI release)
ASSETS = {
    # key: (label, price symbol, flow symbol (volume), in USD?)
    "in_eq":  ("Indian equity", "^NSEI", "NIFTYBEES.NS", False),
    "us_eq":  ("US equity", "SPY", "SPY", True),
    "us_bond": ("US bonds", "TLT", "TLT", True),
    "fd":     ("Bank fixed deposits", None, None, False),
    "gold":   ("Gold", "GC=F", "GLD", True),
    "silver": ("Silver", "SI=F", "SLV", True),
    "crypto": ("Crypto", "BTC-USD", "BTC-USD", True),
}
BASE_MIX = {"in_eq": 35, "us_eq": 15, "us_bond": 5, "fd": 20, "gold": 12, "silver": 5, "crypto": 8}
TILT_MAX = 0.5              # tilt at most +-50% of the base weight
FLOW_MOM_W = 0.55           # asset score = 55% momentum/flow + 45% macro fit

# ---------------------------------------------------------------- crypto
CRYPTO_TOP = 50
STABLES = {"usdt", "usdc", "dai", "fdusd", "tusd", "usde", "usds", "pyusd", "usdd", "busd", "frax", "usd1",
           "rlusd", "susde", "usdtb", "bfusd", "usdf", "gho", "lusd", "eurc", "usdg", "usd0", "buidl", "usyc"}
SKIP_COIN_WORDS = ("wrapped", "staked", "bridged", "liquid staking", " restaked", "wbtc", "steth", "tokenized",
                   "heloc", "treasur", "gold", "euro", " fund", "yield", "usd")
SKIP_COINS = {"xaut", "paxg", "usdy", "ousg", "figr_heloc", "eursafo", "syrupusdc", "buidl", "usyc"}
MIN_COIN_VOL = 1.0          # coins whose daily moves average under 1% (stable-like assets) are left out
YAHOO_COIN = {"sui": "SUI20947-USD", "uni": "UNI7083-USD", "ton": "TON11419-USD", "apt": "APT21794-USD",
              "pepe": "PEPE24478-USD", "hype": "HYPE32196-USD", "tao": "TAO22974-USD", "arb": "ARB11841-USD",
              "op": "OP-USD", "near": "NEAR-USD", "icp": "ICP-USD", "ena": "ENA-USD", "wld": "WLD-USD",
              "mnt": "MNT27075-USD", "pol": "POL28321-USD", "kas": "KAS-USD", "bgb": "BGB-USD"}

# ---------------------------------------------------------------- commodities (COMEX, USD)
COMMODS = {"gold": ("GC=F", "Gold", "COMEX:GC1!"), "silver": ("SI=F", "Silver", "COMEX:SI1!"),
           "copper": ("HG=F", "Copper", "COMEX:HG1!"),
           # added 26 Nov 2026 (his request): long + short ideas, no Euphoria meter yet (not backtested)
           "brent": ("BZ=F", "Brent crude", "TVC:UKOIL"), "aluminium": ("ALI=F", "Aluminium", "COMEX:ALI1!"),
           # steel added 26 Nov 2026 (his request): US Midwest hot-rolled coil futures, thinly traded
           "steel": ("HRC=F", "Steel (HRC)", "COMEX:HRC1!")}
# exchange and price unit shown on the Commodities cards
COMMOD_INFO = {"gold": ("COMEX", "$/oz"), "silver": ("COMEX", "$/oz"), "copper": ("COMEX", "$/lb"),
               "brent": ("Brent futures", "$/bbl"), "aluminium": ("COMEX", "$/t"),
               "steel": ("COMEX HRC", "$/short ton")}

# ---------------------------------------------------------------- US equity
US_SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLE": "Energy", "XLV": "Health Care",
              "XLY": "Consumer Discretionary", "XLP": "Consumer Staples", "XLI": "Industrials",
              "XLB": "Materials", "XLU": "Utilities", "XLRE": "Real Estate", "XLC": "Communication Services"}
US_STYLE = {"QQQ": "Nasdaq 100 (growth)", "IWM": "Small caps", "RSP": "Equal-weight S&P", "DIA": "Dow 30"}
# Money flow by theme (his request, 31 Dec 2026): ETF -> (theme, family, stocks looked at for "leading stocks").
# The flow is measured on the ETF; only stocks in the daily scan can be shown as leaders.
US_THEMES = {
    "SMH": ("Semiconductors", "Technology", ["NVDA", "AVGO", "AMD", "MU", "AMAT", "LRCX", "KLAC", "TXN", "ADI", "QCOM", "INTC", "MRVL", "MPWR", "ON", "TER"]),
    "IGV": ("Software", "Technology", ["MSFT", "ORCL", "CRM", "NOW", "ADBE", "INTU", "PLTR", "SNPS", "CDNS", "WDAY", "ADSK", "DDOG"]),
    "CIBR": ("Cybersecurity", "Technology", ["PANW", "FTNT", "CRWD", "OKTA", "ZS", "GEN"]),
    "SKYY": ("Cloud computing", "Technology", ["AMZN", "GOOGL", "MSFT", "ORCL", "ANET", "AKAM", "DELL", "HPE", "NTAP"]),
    "BOTZ": ("Robotics and AI", "Technology", ["NVDA", "ISRG", "ROK", "TER", "EMR", "CGNX"]),
    "QTUM": ("Quantum computing", "Technology", ["IBM", "HON", "GOOGL", "NVDA", "AMD"]),
    "XLC": ("Media and internet", "Technology", ["META", "GOOGL", "NFLX", "DIS", "TTWO", "EA", "WBD", "LYV"]),
    "BLOK": ("Blockchain and crypto stocks", "Financials", ["COIN", "HOOD", "XYZ", "CME", "IBKR"]),
    "KRE": ("Regional banks", "Financials", ["TFC", "PNC", "USB", "FITB", "HBAN", "RF", "CFG", "KEY", "MTB"]),
    "KBWB": ("Large banks", "Financials", ["JPM", "BAC", "WFC", "C", "GS", "MS"]),
    "KIE": ("Insurance", "Financials", ["PGR", "TRV", "CB", "ALL", "AIG", "MET", "PRU", "HIG"]),
    "XOP": ("Oil and gas producers", "Energy and power", ["XOM", "CVX", "COP", "EOG", "OXY", "DVN", "FANG", "EQT", "APA"]),
    "OIH": ("Oil services", "Energy and power", ["SLB", "HAL", "BKR"]),
    "URA": ("Uranium and nuclear", "Energy and power", ["CEG", "VST", "BWXT"]),
    "GRID": ("Power grid equipment", "Energy and power", ["ETN", "GEV", "PWR", "HUBB", "EMR"]),
    "TAN": ("Solar", "Energy and power", ["FSLR", "ENPH"]),
    "GDX": ("Gold miners", "Metals", ["NEM"]),
    "SIL": ("Silver miners", "Metals", []),
    "COPX": ("Copper miners", "Metals", ["FCX"]),
    "SLX": ("Steel", "Metals", ["NUE", "STLD"]),
    "REMX": ("Rare earths and lithium", "Metals", ["ALB"]),
    "ITA": ("Defence and aerospace", "Industry", ["GE", "RTX", "LMT", "NOC", "GD", "BA", "HWM", "LHX", "TDG", "AXON"]),
    "PAVE": ("US infrastructure", "Industry", ["CAT", "DE", "URI", "PWR", "VMC", "MLM", "ETN", "TT"]),
    "IYT": ("Transport", "Industry", ["UBER", "UNP", "UPS", "FDX", "CSX", "NSC", "ODFL"]),
    "JETS": ("Airlines", "Industry", ["DAL", "UAL", "LUV"]),
    "XBI": ("Biotech", "Healthcare", ["VRTX", "REGN", "GILD", "AMGN", "BIIB", "MRNA", "INCY"]),
    "IHI": ("Medical devices", "Healthcare", ["ISRG", "ABT", "MDT", "SYK", "BSX", "EW", "DXCM"]),
    "PPH": ("Large drug makers", "Healthcare", ["LLY", "JNJ", "MRK", "ABBV", "PFE", "BMY", "MCK", "COR"]),
    "XRT": ("Retail", "Consumer", ["AMZN", "WMT", "COST", "TGT", "ROST", "TJX", "BBY", "ULTA"]),
    "ITB": ("Home builders", "Consumer", ["DHI", "LEN", "PHM", "NVR", "HD", "LOW", "SHW"]),
    "PEJ": ("Travel and leisure", "Consumer", ["BKNG", "MAR", "HLT", "RCL", "CCL", "ABNB", "EXPE"]),
}
FLOW_IN, FLOW_OUT, FLOW_CMF = 55, 40, 0.05   # money labels, see gmd/usflow.py
US_MIN_PRICE = 10
US_MIN_DOLLAR_VOL = 50e6    # 20-day average $ volume
US_W = {"spx": 20, "ndx": 10, "b50": 15, "b200": 10, "nhnl": 10, "vix": 15, "credit": 10, "news": 10}
US_FALLBACK = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "TSLA", "BRK-B", "JPM", "LLY", "V",
               "UNH", "XOM", "MA", "COST", "HD", "PG", "JNJ", "NFLX", "ABBV", "BAC", "CRM", "ORCL", "AMD",
               "KO", "CVX", "MRK", "PEP", "ADBE", "WMT", "TMO", "LIN", "MCD", "CSCO", "ACN", "ABT", "WFC",
               "DIS", "INTU", "QCOM", "IBM", "GE", "CAT", "TXN", "AMGN", "NOW", "PM", "GS", "ISRG", "UBER",
               "SPGI", "BKNG", "RTX", "HON", "PLTR", "AMAT", "MU", "LRCX", "PANW", "ANET", "KLAC", "CEG"]

# Specific business group shown in bold on the US Top 5 cards (his request, 31 Dec 2026: "OKTA = Cybersecurity").
# Hand-picked where the official GICS sub-industry is too vague; every other stock shows its sub-industry.
US_GROUPS = {
    "Cybersecurity": ["PANW", "FTNT", "CRWD", "OKTA", "GEN", "ZS", "CHKP", "NET"],
    "AI and data software": ["PLTR", "SNOW", "DDOG", "MDB"],
    "AI chips": ["NVDA", "AMD", "AVGO", "MRVL", "ARM"],
    "Memory and storage": ["MU", "SNDK", "WDC", "STX", "NTAP", "PSTG"],
    "Chip equipment": ["AMAT", "LRCX", "KLAC", "ASML", "TER"],
    "Analog and power chips": ["TXN", "ADI", "NXPI", "MCHP", "ON", "MPWR"],
    "Servers and networking": ["ANET", "CSCO", "DELL", "HPE", "SMCI", "CIEN"],
    "Chip design software": ["SNPS", "CDNS"],
    "Payments": ["V", "MA", "PYPL", "AXP", "FISV", "FIS", "GPN", "XYZ"],
    "Crypto and trading platforms": ["COIN", "HOOD", "IBKR"],
    "Power for data centres": ["CEG", "VST", "NRG"],
    "Power equipment": ["GEV", "ETN", "HUBB", "PWR"],
}
US_DOC_V = 3                 # raise when gm_us gets new fields: the next scan then runs even if one ran recently
US_GROUP_MIN = 3             # show the group's average move only when it has this many scanned stocks

# US Top 5 (his choices, 31 Dec 2026): momentum + early trend in one list, best 5 by score, trailing stop.
T5_N = 5
T5_VIEW = "trend"
# Weights and stop distance picked on 2018-2021 and checked on 2022-2026 (tests/us_top5_backtest.py):
# price strength alone beat every blend with trend / setup / volume / sector (macro = sector here).
T5_W = {"momentum": 100, "trend": 0, "setup": 0, "volume": 0, "macro": 0}
T5_LONG_RS = False           # True = add 12-month strength to the 3/6-month rank
T5_MO_RS = 0.80              # momentum: relative strength in the top 20%
T5_NEAR_HIGH = 0.10          # momentum: within 10% of the 1-year high
T5_ET_RS1 = 0.70             # early trend: 1-month strength in the top 30%
T5_ET_WEAK = 0.25            # early trend: at least 25% of the last 126 sessions in a weak phase
T5_ET_QUIET = 40             # early trend: first 50-day high in this many sessions
T5_FRESH = 5                 # a signal stays on the list for 5 sessions...
T5_CHASE_ATR = 1.5           # ...while the price is within 1.5 ATR of the signal close
T5_TRAIL_ATR = 6.0           # trailing stop distance in ATR
T5_MIN_ATR_PCT = 0.7         # average daily range under 0.7% = price pinned (usually an agreed takeover): left out
T5_MAX_DAYS = 365            # safety limit only; the trailing stop is the exit

# Long-term ideas (large and mega caps). Untested starting values.
LT_MIN_MCAP = 50e9           # US $
LT_W = {"quality": 35, "growth": 30, "value": 20, "trend": 15}
LT_TOP_N = 15
LT_MAX_PER_SECTOR = 3
LT_THEME_N = 4
LT_PE_HIGH = 40              # warn "expensive" from this P/E
LT_EPS_JUMP = 100            # warn when earnings per share rose this much (%) in a year: may be a cycle peak
LT_AI_DAYS = 6.5             # AI note on each company is renewed about weekly
# Hand-picked theme lists (only members that pass the size and profit rules are shown)
LT_THEMES = {
    "AI and chips": ["NVDA", "AVGO", "AMD", "MU", "AMAT", "LRCX", "KLAC", "QCOM", "TXN", "ANET"],
    "Cloud and software": ["MSFT", "GOOGL", "AMZN", "ORCL", "CRM", "NOW", "ADBE", "INTU", "PANW", "PLTR"],
    "Healthcare": ["LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ABT", "ISRG", "AMGN", "VRTX"],
    "Consumer": ["AAPL", "COST", "WMT", "PG", "KO", "PEP", "MCD", "HD", "NFLX", "BKNG"],
    "Banks and payments": ["JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "BLK", "SPGI", "AXP"],
    "Industry and power": ["GE", "GEV", "CAT", "ETN", "HON", "RTX", "UBER", "CEG", "VST", "LIN"],
}

# ---------------------------------------------------------------- setups (both views)
# Swing: 4-hour candles (crypto, commodities) or daily (US); Positional: daily candles + weekly trend.
VIEWS = {
    "swing": {"pb_ema": 20, "base_min": 8, "base_max": 30, "base_atr": 3.0, "target_r": 2.0, "max_days": 14,
              "stop_max_atr": 3.0, "lookback_hi": 20},
    "positional": {"pb_ema": 50, "base_min": 15, "base_max": 60, "base_atr": 4.5, "target_r": 3.0, "max_days": 90,
                   "stop_max_atr": 3.5, "lookback_hi": 50},
}
BASE_DRIFT = 0.5            # base: first-to-last close move <= 50% of the base range (sideways)
BO_BODY = 0.5               # breakout candle body >= 50% of its range
BO_CLEAR_ATR = 0.1          # close beyond the base by >= 0.1 ATR
BO_VOL = 1.3                # breakout volume >= 1.3x the 20-candle average (where volume exists)
PB_ZONE_ATR = 0.5           # pullback low within 0.5 ATR of the pullback EMA
PB_RSI = (38, 68)           # RSI at the pullback signal (long; short is the mirror)
ML_NEAR_HIGH = 0.05         # momentum leader: within 5% of the 1-year high
STOP_BUFFER_ATR = 0.2
SCORE_W = {"trend": 25, "momentum": 20, "setup": 25, "volume": 10, "macro": 20}
MIN_SCORE = 50              # ideas below this are listed as "watch" only, not logged

# My Trades (his choices, 26 Nov 2026): round-trip cost deducted from net % per asset class
# (edit to match your broker / exchange), auto-close at the stop only.
TRADE_COST_PCT = {"us": 0.2, "crypto": 0.2, "commodities": 0.05}
