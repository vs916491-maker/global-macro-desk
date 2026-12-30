"""Rules check for the AI news tab. Run: python tests/ainews_check.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gmd import ainews as A  # noqa: E402

same = lambda a, b: A.same_story(A._words(a), A._words(b))  # noqa: E731
assert same("Google Confirms Hackers Stole Gemini 4 AI Model Code in Christmas Cyberattack",
            "Google confirms Gemini AI code theft in Christmas cyberattack")
assert same("Oracle's $15.7bn Broadcom Loan Raises Questions Over OpenAI's AI Infrastructure Expansion",
            "Oracle Arranges Up to $15.7B for OpenAI Chips, Report Says")
assert not same("Jensen Huang gives away $126 million in Nvidia shares. His family still holds $115 billion",
                "Investigations deepen around Nvidia and Jensen Huang")
assert not same("Nvidia unveils new AI chip for China", "Nvidia AI chip sales to China banned by court")
assert A.is_ai("OpenAI launches new model") and A.is_ai("AI stocks fall")
assert not A.is_ai("Air India adds flights to Dubai") and not A.is_ai("Rain hits Chennai")
assert A.usd_bn("Up to $15.7 Billion financing") == 15.7 and A.usd_bn("$2.6 billion AI stock with Nvidia ties") == 0
assert A.usd_bn("$1 Trillion pressure") == 1000
hi, tip = A.classify("Nvidia shares plunge as US tightens AI chip export controls"), A.classify("3 best AI stocks to buy now")
assert hi["pts"] >= A.IMPACT["high"] and "chips" in hi["groups"] and hi["tickers"][0]["t"] == "NVDA" and "policy" in hi["cats"]
assert tip["pts"] < 0
assert A.classify("Doctors use meta-analysis and AI")["tickers"] == []
assert "in_it" in A.classify("Infosys, TCS fall as new AI tool raises outsourcing fears")["groups"]
print("AI news rules OK")
