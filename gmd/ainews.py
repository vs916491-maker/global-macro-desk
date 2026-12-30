"""AI news tab: AI developments, AI + cybersecurity, chips / data centres, deals, rules, jobs (doc `gm_ainews`).

Free RSS feeds and fixed word rules, no paid API. Kept apart from gmd/news.py on purpose: these headlines never
feed the macro scores, the news tone or the ideas. The same story from several outlets is grouped into one row.
Impact (High / Medium / Low) = how likely the story is to matter for markets, not whether it is good or bad.
Points are in IMPACT below; untested starting values."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import sources
from .news import GN, GNI, score_headline

FEEDS = [
    ("Google News: AI", GN + "artificial+intelligence+when:1d"),
    ("Google News: AI stocks", GN + "AI+stocks+market+when:2d"),
    ("Google News: AI labs", GN + "OpenAI+OR+Anthropic+OR+%22Google+DeepMind%22+OR+xAI+when:2d"),
    ("Google News: AI cybersecurity", GN + "AI+cybersecurity+when:3d"),
    ("Google News: AI cyberattack", GN + "AI+cyberattack+OR+hackers+OR+deepfake+when:3d"),
    ("Google News: AI chips", GN + "Nvidia+OR+%22AI+chips%22+OR+%22AI+chip%22+when:2d"),
    ("Google News: AI data centres", GN + "AI+%22data+center%22+power+OR+capex+OR+spending+when:3d"),
    ("Google News: AI rules", GN + "AI+regulation+OR+%22export+controls%22+OR+lawsuit+when:3d"),
    ("Google News: AI India", GNI + "AI+Infosys+OR+TCS+OR+%22IT+stocks%22+OR+%22Indian+IT%22+when:3d"),
    ("CNBC Technology", "https://www.cnbc.com/id/19854910/device/rss/rss.html"),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("Ars Technica AI", "https://arstechnica.com/ai/feed/"),
    ("OpenAI", "https://openai.com/news/rss.xml"),
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
    ("Economic Times Tech", "https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms"),
]
MAX_AGE_H = 96
KEEP = 250

CATS = {"cyber": "AI + cybersecurity", "models": "New models and products", "chips": "Chips, data centres, power",
        "money": "Deals, earnings, spending", "policy": "Rules and courts", "work": "Jobs and IT services"}
WORDS = {
    "cyber": ["cybersecurity", "cyber security", "cyber", "cyberattack", "cyberattacks", "hack", "hacker", "hackers",
              "hacked", "hacking", "breach", "breaches", "ransomware", "malware", "phishing", "zero-day", "deepfake",
              "deepfakes", "vulnerability", "vulnerabilities", "exploit", "exploits", "data leak", "infostealer",
              "prompt injection", "botnet", "stole", "steal", "theft", "cyber attack", "cyber attacks", "crowdstrike", "palo alto networks", "fortinet", "zscaler", "okta", "sentinelone"],
    "models": ["launches", "launch", "unveils", "unveil", "releases", "release", "rolls out", "introduces", "debuts",
               "new model", "ai model", "ai models", "open-source", "open source", "benchmark", "chatbot", "ai agent",
               "ai agents", "agentic", "gpt", "chatgpt", "claude", "gemini", "llama", "grok", "deepseek", "qwen",
               "mistral", "copilot", "agi", "superintelligence"],
    "chips": ["chip", "chips", "chipmaker", "chipmakers", "gpu", "gpus", "semiconductor", "semiconductors", "nvidia",
              "amd", "broadcom", "tsmc", "micron", "memory", "hbm", "foundry", "data center", "data centers",
              "data centre", "data centres", "datacenter", "power grid", "electricity", "nuclear", "megawatt",
              "gigawatt", "gigawatts", "compute"],
    "money": ["earnings", "revenue", "profit", "guidance", "forecast", "capex", "spending", "invest", "invests",
              "investment", "funding", "raises", "valuation", "ipo", "acquire", "acquires", "acquisition", "merger",
              "deal", "buyout", "stake", "billion", "trillion", "shares", "stock", "stocks", "bubble", "debt", "bond",
              "bonds", "selloff", "sell-off"],
    "policy": ["regulation", "regulations", "regulator", "regulators", "regulate", "ban", "bans", "banned", "lawsuit",
               "sues", "sued", "court", "judge", "antitrust", "export control", "export controls", "export curbs",
               "executive order", "ai act", "legislation", "bill", "congress", "senate", "white house", "copyright",
               "probe", "investigation", "investigations", "criminal charges", "ftc", "tariff", "tariffs", "sanctions", "meity", "pentagon"],
    "work": ["layoffs", "layoff", "job cuts", "jobs", "hiring", "workforce", "workers", "employees", "unemployment",
             "outsourcing", "it services", "indian it", "it stocks", "infosys", "tcs", "wipro", "hcltech",
             "tech mahindra", "automation", "productivity"],
}

# name in the headline -> (ticker shown, TradingView symbol, market group)
COMPANIES = {
    "nvidia": ("NVDA", "NASDAQ:NVDA", "chips"), "amd": ("AMD", "NASDAQ:AMD", "chips"),
    "broadcom": ("AVGO", "NASDAQ:AVGO", "chips"), "tsmc": ("TSM", "NYSE:TSM", "chips"),
    "micron": ("MU", "NASDAQ:MU", "chips"), "intel": ("INTC", "NASDAQ:INTC", "chips"),
    "asml": ("ASML", "NASDAQ:ASML", "chips"), "qualcomm": ("QCOM", "NASDAQ:QCOM", "chips"),
    "super micro": ("SMCI", "NASDAQ:SMCI", "chips"), "microsoft": ("MSFT", "NASDAQ:MSFT", "mega"),
    "google": ("GOOGL", "NASDAQ:GOOGL", "mega"), "alphabet": ("GOOGL", "NASDAQ:GOOGL", "mega"),
    "amazon": ("AMZN", "NASDAQ:AMZN", "mega"), "aws": ("AMZN", "NASDAQ:AMZN", "mega"),
    "meta": ("META", "NASDAQ:META", "mega"), "apple": ("AAPL", "NASDAQ:AAPL", "mega"),
    "tesla": ("TSLA", "NASDAQ:TSLA", "mega"), "oracle": ("ORCL", "NYSE:ORCL", "mega"),
    "anthropic": ("ANT", "NASDAQ:ANT", "software"), "coreweave": ("CRWV", "NASDAQ:CRWV", "mega"),
    "palantir": ("PLTR", "NASDAQ:PLTR", "software"), "salesforce": ("CRM", "NYSE:CRM", "software"),
    "adobe": ("ADBE", "NASDAQ:ADBE", "software"), "servicenow": ("NOW", "NYSE:NOW", "software"),
    "ibm": ("IBM", "NYSE:IBM", "software"), "accenture": ("ACN", "NYSE:ACN", "in_it"),
    "crowdstrike": ("CRWD", "NASDAQ:CRWD", "security"), "palo alto networks": ("PANW", "NASDAQ:PANW", "security"),
    "fortinet": ("FTNT", "NASDAQ:FTNT", "security"), "zscaler": ("ZS", "NASDAQ:ZS", "security"),
    "okta": ("OKTA", "NASDAQ:OKTA", "security"), "sentinelone": ("S", "NYSE:S", "security"),
    "cloudflare": ("NET", "NYSE:NET", "security"), "check point": ("CHKP", "NASDAQ:CHKP", "security"),
    "vertiv": ("VRT", "NYSE:VRT", "power"), "constellation energy": ("CEG", "NASDAQ:CEG", "power"),
    "vistra": ("VST", "NYSE:VST", "power"), "ge vernova": ("GEV", "NYSE:GEV", "power"),
    "bloom energy": ("BE", "NYSE:BE", "power"), "infosys": ("INFY", "NSE:INFY", "in_it"),
    "tcs": ("TCS", "NSE:TCS", "in_it"), "wipro": ("WIPRO", "NSE:WIPRO", "in_it"),
    "hcltech": ("HCLTECH", "NSE:HCLTECH", "in_it"), "tech mahindra": ("TECHM", "NSE:TECHM", "in_it"),
}
GROUPS = {"chips": "Chip stocks", "mega": "Big tech / cloud", "security": "Cybersecurity stocks", "power": "Power and data centres",
          "software": "Software stocks", "in_it": "Indian IT"}
GROUP_WORDS = {
    "chips": ["chip", "chips", "gpu", "gpus", "semiconductor", "semiconductors", "hbm", "memory", "chipmaker", "chipmakers"],
    "power": ["electricity", "power grid", "nuclear", "gigawatt", "gigawatts", "megawatt", "power demand", "data center",
              "data centers", "data centre", "data centres"],
    "mega": ["hyperscaler", "hyperscalers", "cloud", "big tech", "capex"],
    "software": ["software stocks", "saas", "enterprise software"],
    "in_it": ["indian it", "it services", "it stocks", "nifty it", "outsourcing"],
    "security": ["cybersecurity stocks", "cybersecurity", "ransomware", "cyberattack", "cyberattacks", "zero-day"],
}

IMPACT = {"market_move": 25, "results": 20, "money_1bn": 15, "money_10bn": 25, "policy": 20, "cyber_event": 20,
          "listed": 12, "lab": 10, "extra_source": 8, "extra_source_max": 24, "old_24h": -8, "old_48h": -16,
          "opinion": -35, "high": 50, "medium": 20}
MOVE = ["plunge", "plunges", "plunged", "tumble", "tumbles", "tumbled", "slump", "slumps", "selloff", "sell-off", "rout",
        "crash", "crashes", "sinks", "surge", "surges", "surged", "soar", "soars", "soared", "rally", "rallies", "jump",
        "jumps", "jumped", "fall", "falls", "fell", "drop", "drops", "slip", "slips", "slide", "slides", "drag", "dragging",
        "wipes", "volatile", "bubble"]
MARKET = ["stock", "stocks", "shares", "nasdaq", "s&p", "wall street", "nifty", "market", "markets", "investors", "futures"]
RESULTS = ["earnings", "guidance", "forecast", "outlook", "capex", "revenue", "profit warning"]
POLICY_HARD = ["export control", "export controls", "export curbs", "ban", "bans", "banned", "antitrust", "executive order",
               "tariff", "tariffs", "sanctions", "court", "ai act", "criminal charges", "probe", "investigation",
               "investigations", "congress"]
CYBER_HARD = ["breach", "breaches", "ransomware", "zero-day", "cyberattack", "cyberattacks", "cyber attack",
              "hacked", "hackers", "stole", "theft", "outage", "state of emergency"]
LABS = ["openai", "anthropic", "deepmind", "xai", "deepseek", "mistral"]
OPINION = ["stocks to buy", "stock to buy", "best ai stocks", "best stocks", "better buy", "should you buy", "is it a buy",
           "time to buy", "prediction", "millionaire", "motley fool", "no-brainer", "top picks", "reasons to", "horoscope",
           "how to", "opinion", "podcast", "webinar", "market size", "cagr", "market report", "stock to own",
           "should i invest", "generational", "massive upside", "here's what", "worth this much", "gaining attention", "intern", "cramer",
           "buy signal", "price target", "isn't the time to"]
# outlets that mostly publish stock tips
TIPS = ["motley fool", "stocktwits", "moomoo", "simply wall st", "24/7 wall st", "zacks", "insider monkey", "tipranks", "benzinga"]

AI_CASE = re.compile(r"(?<![A-Za-z])(?:A\.?I\.?|AGI|GenAI|LLMs?|GPT(?:-?\d[\w.]*)?)(?![A-Za-z])")
AI_WORDS = ["artificial intelligence", "openai", "anthropic", "chatgpt", "deepmind", "deepseek", "xai", "nvidia", "generative",
            "machine learning", "agentic", "deepfake", "deepfakes", "copilot", "chatbot", "chatbots", "superintelligence",
            "large language model", "neural network", "mistral ai", "hyperscaler", "hyperscalers"]
STOP = set("the a an of to in on for and or as at by with from is are was be its it this that new says say said after over "
           "how why what who will can could may more than into up out amid about ai".split())


def _has(text: str, words) -> list[str]:
    return [w for w in words if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text)]


def is_ai(title: str, desc: str = "") -> bool:
    return bool(AI_CASE.search(title) or _has(title.lower(), AI_WORDS) or len(AI_CASE.findall(desc)) >= 2)


def usd_bn(text: str) -> float:
    """Largest dollar amount in the headline, in billions."""
    best = 0.0
    # "$2.6 billion AI stock" is a company's size, not a deal
    for n, u in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?-?(billion|bn|b|trillion|tn|t)(?![a-z])(?! (?:ai )?(?:stock|company|startup))", text.lower()):
        best = max(best, float(n.replace(",", "")) * (1000 if u[0] == "t" else 1))
    return best


def classify(title: str, desc: str = "", source: str = "") -> dict:
    low = title.lower()
    cats = [k for k, ws in WORDS.items() if _has(low, ws)]
    names = _has(low, COMPANIES)
    if "meta" in names and not re.search(r"(?<![A-Za-z])Meta(?![A-Za-z-])", title):
        names.remove("meta")
    ticks, groups = [], []
    for n in names:
        t, tv, g = COMPANIES[n]
        if t not in [x["t"] for x in ticks]:
            ticks.append({"t": t, "tv": tv})
        groups.append(g)
    groups += [g for g, ws in GROUP_WORDS.items() if _has(low, ws)]
    pts, why = 0, []

    def add(key, text):
        nonlocal pts
        pts += IMPACT[key]
        if text:
            why.append(text)
    if _has(low, MOVE) and (_has(low, MARKET) or names):
        add("market_move", "prices already moving")
    if _has(low, RESULTS):
        add("results", "results, guidance or spending")
    amt = usd_bn(title)
    if amt >= 10:
        add("money_10bn", "deal or spending of $10B+")
    elif amt >= 1:
        add("money_1bn", "deal or spending of $1B+")
    if _has(low, POLICY_HARD):
        add("policy", "rule, ban or court action")
    if _has(low, CYBER_HARD):
        add("cyber_event", "security incident")
    if ticks:
        add("listed", "listed company named")
    elif _has(low, LABS):
        add("lab", "leading AI lab")
    if _has(low.replace("’", "'"), OPINION) or title.rstrip().endswith("?") or any(t in source.lower() for t in TIPS):
        add("opinion", None)
    return {"cats": cats or ["models" if _has(low, LABS) else "other"], "tickers": ticks[:5],
            "groups": list(dict.fromkeys(groups))[:4], "pts": pts, "why": why, "risk": score_headline(title, desc)["risk"]}


SAME = {"stolen": "theft", "stole": "theft", "steal": "theft", "hack": "hacker", "hacked": "hacker", "hacking": "hacker",
        "attacker": "hacker", "arrange": "loan", "financing": "loan"}
COMMON = {"nvidia", "google", "microsoft", "chip", "china", "stock", "share", "model", "market", "investor", "tech",
          "jensen", "huang", "alice", "invest", "investment", "worth", "10", "000"}


def _words(title: str) -> set[str]:
    return {SAME.get(w.rstrip("s"), w.rstrip("s")) for w in re.findall(r"\d+\.\d+|[a-z0-9]+", title.lower()) if w not in STOP and len(w) > 1}


def same_story(a: set[str], b: set[str]) -> bool:
    both = a & b
    share = len(both) / max(1, min(len(a), len(b)))
    amount = any(re.match(r"\d+\.\d", w) for w in both)          # an exact figure such as 15.7 in both headlines
    return (len(both) >= 4 and share >= 0.6) or (len(both) >= 5 and share >= 0.5) or (amount and len(both) >= 3) \
        or (len(both - COMMON) >= 2 and len(both) >= 3 and bool(_has(" ".join(both), COMPANIES)) and share >= 0.42)


def group(items: list[dict]) -> list[dict]:
    """Same story from several outlets -> one row (highest-impact headline shown, outlets counted)."""
    out: list[dict] = []
    for it in items:
        ws = _words(it["title"])
        hit = next((g for g in out if any(same_story(ws, w) for w in g["_w"])), None)
        if hit:
            if len(hit["_w"]) < 6:                     # compare with the first few headlines only, so rows do not chain
                hit["_w"].append(ws)
            if it["source"] not in hit["sources"]:
                hit["sources"].append(it["source"])
            if it["pts"] > hit["pts"]:
                hit.update({k: it[k] for k in ("title", "link", "source", "cats", "tickers", "groups", "pts", "why", "risk")})
        else:
            out.append({**it, "sources": [it["source"]], "_w": [ws]})
    return out


def finish(g: dict) -> dict:
    n = len(g["sources"])
    pts = g["pts"] + min(IMPACT["extra_source_max"], IMPACT["extra_source"] * (n - 1))
    pts += IMPACT["old_48h"] if g["age_h"] > 48 else IMPACT["old_24h"] if g["age_h"] > 24 else 0
    why = g["why"] + ([f"{n} outlets"] if n > 1 else [])
    lvl = "High" if pts >= IMPACT["high"] else "Medium" if pts >= IMPACT["medium"] else "Low"
    keep = ("title", "link", "source", "ts", "age_h", "cats", "tickers", "groups", "risk")
    cats = [c for c in g["cats"] if c != "other"] or ["other"]
    return {**{k: g[k] for k in keep}, "cats": cats, "n": n, "impact": max(0, min(100, pts)), "level": lvl, "why": why}


def collect() -> dict:
    with ThreadPoolExecutor(8) as ex:
        lists = list(ex.map(lambda f: sources.rss(f[1], f[0], 60), FEEDS))
    now = datetime.now(timezone.utc)
    seen, items = set(), []
    for it in (x for lst in lists for x in lst):
        if it["source"].startswith("Google News") and " - " in it["title"]:
            t, _, src = it["title"].rpartition(" - ")
            it["title"], it["source"] = t, src
            it["desc"] = ""                      # Google News descriptions only repeat the title and outlet
        key = re.sub(r"[^a-z0-9]", "", it["title"].lower())[:70]
        age = (now - datetime.fromisoformat(it["ts"])).total_seconds() / 3600
        if key in seen or not -2 <= age <= MAX_AGE_H or not re.match(r"https?://", it["link"] or ""):
            continue
        if not is_ai(it["title"], it.get("desc", "")):
            continue
        seen.add(key)
        it["age_h"] = round(max(0, age), 1)
        it.update(classify(it["title"], it.get("desc", ""), it["source"]))
        items.append(it)
    items.sort(key=lambda x: x["ts"], reverse=True)
    stories = [finish(g) for g in group(items)]
    top = sorted((s for s in stories if s["level"] != "Low" and s["age_h"] <= 48), key=lambda s: (-s["impact"], s["age_h"]))[:8]
    # Low rows are dropped first when there are too many, so the list keeps what matters
    keep = sorted(stories, key=lambda s: ({"High": 0, "Medium": 1, "Low": 2}[s["level"]], s["age_h"]))[:KEEP]
    keep.sort(key=lambda s: s["ts"], reverse=True)
    return {"updated": now.isoformat(timespec="seconds"), "items": keep, "top": top, "headlines": len(items),
            "stories": len(stories), "feeds": len(FEEDS), "feeds_ok": sum(1 for x in lists if x), "cat_names": CATS,
            "group_names": GROUPS}
