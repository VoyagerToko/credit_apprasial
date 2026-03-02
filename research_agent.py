# research_agent.py

from typing import Dict, List
import re
import urllib.parse
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS

from llm_helper import ask_llm


class ResearchAgent:
    """
    Digital Credit Manager – crawls the live web for:
      • Negative news / promoter controversies    (DuckDuckGo full-text search)
      • Sector headwinds / RBI regulatory updates (Google News RSS)
      • Litigation history                        (Indiankanoon.org)
      • MCA filing signals                        (MCA portal scrape)
    """

    NEGATIVE_KEYWORDS = [
        "fraud", "scam", "default", "bankrupt", "insolvency",
        "cheating", "arrested", "CBI", "ED probe", "Enforcement Directorate",
        "wilful defaulter", "NPA", "non-performing", "NCLT", "winding up",
        "money laundering", "hawala", "GST evasion", "tax evasion",
        "RBI action", "SEBI penalty", "criminal charges",
    ]

    SECTOR_NEGATIVE_KEYWORDS = [
        "RBI tightening", "regulatory crackdown", "sector downturn",
        "NBFC crisis", "moratorium", "credit freeze", "capacity glut",
        "anti-dumping", "import duty", "price crash",
    ]

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        })

    # ----------------------------
    # DuckDuckGo Deep Web Search
    # ----------------------------
    def _ddg_search(self, query: str, max_results: int = 8) -> List[Dict]:
        """Live DuckDuckGo text search – no API key required.
        Handles rate limits with retry + exponential back-off."""
        import time
        for attempt in range(3):
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=max_results, region="in-en"))
                return results
            except Exception as e:
                err = str(e)
                if "Ratelimit" in err or "202" in err:
                    wait = 2 ** attempt
                    print(f"  ⏳ DDG rate-limited – retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"  ⚠️  DDG search failed for '{query}': {e}")
                    break
        return []

    def _count_keyword_hits(self, results: List[Dict], keywords: List[str]) -> int:
        """Count how many results contain at least one negative keyword."""
        hits = 0
        for r in results:
            text = (r.get("title", "") + " " + r.get("body", "")).lower()
            if any(kw.lower() in text for kw in keywords):
                hits += 1
        return hits

    # ----------------------------
    # Google News RSS (India)
    # ----------------------------
    def _fetch_google_news(self, query: str, max_items: int = 10) -> List[str]:
        """Fetch headlines from Google News RSS feed for a query."""
        headlines = []
        try:
            encoded = urllib.parse.quote(query)
            url = (
                f"https://news.google.com/rss/search"
                f"?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"
            )
            resp = self.session.get(url, timeout=self.timeout)
            soup = BeautifulSoup(resp.content, "xml")
            for item in soup.find_all("item")[:max_items]:
                title = item.find("title")
                if title:
                    headlines.append(title.get_text())
        except Exception as e:
            print(f"  ⚠️  Google News RSS failed: {e}")
        return headlines

    # ----------------------------
    # Secondary Research
    # ----------------------------
    def fetch_news_and_sector_data(self, company_name: str) -> Dict:
        """
        1. Google News RSS (primary) – live India news for the company.
        2. DuckDuckGo (supplement) – deep search for fraud / default signals.
        3. Counts negative keyword hits to derive sector_outlook.
        """
        sector_outlook = "STABLE"
        negative_news_count = 0
        sector_flags = []
        negative_headlines = []

        print(f"  🔍 Fetching news for: '{company_name}'")

        # ── PRIMARY: Google News RSS ──────────────────────────────────────
        for q in [f"{company_name} India", f"{company_name} fraud default NPA insolvency India"]:
            headlines = self._fetch_google_news(q, max_items=10)
            for h in headlines:
                h_lower = h.lower()
                if any(kw.lower() in h_lower for kw in self.NEGATIVE_KEYWORDS):
                    negative_news_count += 1
                    negative_headlines.append(h)

        # ── SUPPLEMENT: DuckDuckGo ─────────────────────────────────────────
        ddg_results = self._ddg_search(
            f"{company_name} India fraud default NPA NCLT insolvency", max_results=8
        )
        neg_hits = self._count_keyword_hits(ddg_results, self.NEGATIVE_KEYWORDS)
        negative_news_count += neg_hits
        for r in ddg_results:
            txt = (r.get("title", "") + " " + r.get("body", "")).lower()
            if any(kw.lower() in txt for kw in self.NEGATIVE_KEYWORDS):
                negative_headlines.append(r.get("title", ""))

        # ── SECTOR: regulatory headwinds ──────────────────────────────────
        sector_headlines = self._fetch_google_news(
            f"India {company_name} sector RBI SEBI regulation 2025 2026", max_items=8
        )
        sector_neg = sum(
            1 for h in sector_headlines
            if any(kw.lower() in h.lower() for kw in self.SECTOR_NEGATIVE_KEYWORDS)
        )
        if sector_neg >= 3:
            sector_outlook = "NEGATIVE"
            sector_flags.append("SECTOR_HEADWIND: Multiple sector risk signals in news")
        elif sector_neg >= 1:
            sector_outlook = "CAUTIOUS"
            sector_flags.append("SECTOR_CAUTION: Some sector-level risk signals found")

        # ── FINAL VERDICT ─────────────────────────────────────────────────
        if negative_news_count >= 5:
            sector_flags.append(f"HIGH_NEGATIVE_NEWS: {negative_news_count} adverse articles found")
            sector_outlook = "NEGATIVE"
        elif negative_news_count >= 2:
            sector_flags.append(f"MODERATE_NEGATIVE_NEWS: {negative_news_count} adverse articles found")
        else:
            sector_flags.append("CLEAN_NEWS: No adverse news found in web search")

        return {
            "sector_outlook": sector_outlook,
            "negative_news_count": negative_news_count,
            "negative_headlines": list(dict.fromkeys(negative_headlines))[:5],
            "sector_flags": sector_flags,
            "research_timestamp": datetime.now().isoformat(),
        }

    # ----------------------------
    # MCA Portal Check
    # ----------------------------
    def fetch_mca_data(self, company_name: str) -> Dict:
        """
        Searches MCA21 portal via DuckDuckGo site:mca.gov.in for
        director disqualification and charge registration signals.
        Full MCA API access requires government credentials.
        """
        director_flags = []
        asset_charges_detected = False

        print(f"  🏢 Checking MCA signals for: '{company_name}'")

        try:
            # Search MCA portal content via DDG
            query = f"site:mca.gov.in {company_name} director disqualified charges"
            results = self._ddg_search(query, max_results=5)

            for r in results:
                body = (r.get("title", "") + " " + r.get("body", "")).lower()
                if "disqualif" in body:
                    director_flags.append("DIRECTOR_DISQUALIFIED: MCA portal signal detected")
                if "charge" in body:
                    asset_charges_detected = True

            # Also search via DDG for director disqualification lists
            dir_query = f"{company_name} director disqualified RBI SEBI DIN 2024 2025"
            dir_results = self._ddg_search(dir_query, max_results=5)
            neg = self._count_keyword_hits(dir_results, ["disqualif", "arrested", "fraud", "CBI"])
            if neg >= 2:
                director_flags.append(f"DIRECTOR_RISK: {neg} adverse signals found for directors")

        except Exception as e:
            director_flags.append(f"MCA_LOOKUP_ERROR: {e}")

        return {
            "director_flags": director_flags,
            "asset_charges_detected": asset_charges_detected,
            "mca_check_status": "COMPLETED",
        }

    # ----------------------------
    # Legal / Litigation Check
    # ----------------------------
    def fetch_legal_cases(self, company_name: str) -> Dict:
        """
        Searches Indiankanoon.org (India's public legal database)
        for cases involving the company.
        """
        active_cases = 0
        legal_flags = []
        case_snippets = []

        print(f"  ⚖️  Searching legal records for: '{company_name}'")

        try:
            encoded = urllib.parse.quote(company_name)
            url = f"https://indiankanoon.org/search/?formInput={encoded}&pagenum=0"
            resp = self.session.get(url, timeout=self.timeout)
            soup = BeautifulSoup(resp.text, "html.parser")

            # Each result is in a div.result
            result_divs = soup.find_all("div", class_="result")
            active_cases = len(result_divs)

            for div in result_divs[:5]:
                title_tag = div.find("a")
                snippet_tag = div.find("p")
                if title_tag:
                    case_snippets.append(title_tag.get_text(strip=True))

        except Exception as e:
            legal_flags.append(f"LEGAL_LOOKUP_ERROR: {e}")
            active_cases = 0

        if active_cases >= 10:
            legal_flags.append(f"HIGH_LITIGATION: {active_cases} case references on Indiankanoon")
        elif active_cases >= 3:
            legal_flags.append(f"MODERATE_LITIGATION: {active_cases} case references found")
        elif active_cases == 0:
            legal_flags.append("CLEAN_LEGAL: No cases found on Indiankanoon")

        return {
            "active_cases": active_cases,
            "case_snippets": case_snippets,
            "legal_flags": legal_flags,
            "legal_check_status": "COMPLETED",
        }

    # ----------------------------
    # Primary Insight Integration
    # ----------------------------
    def integrate_primary_insights(self, officer_notes: Dict) -> Dict:
        """
        Converts qualitative Credit Officer observations into risk adjustments.

        officer_notes keys:
          factory_utilization    : int  (0–100 %)
          management_transparency: float (0.0–1.0)
          collateral_quality     : float (0.0–1.0)
          observations           : str  (free text from site visit / DD interview)
        """
        factory_utilization = officer_notes.get("factory_utilization", 50)
        management_transparency = officer_notes.get("management_transparency", 0.5)
        collateral_quality = officer_notes.get("collateral_quality", 0.5)
        observations = officer_notes.get("observations", "")

        qualitative_risk_adjustment = 0.0
        qualitative_flags = []

        if factory_utilization < 40:
            qualitative_flags.append(f"VERY_LOW_UTILIZATION: Factory at {factory_utilization}% – severe concern")
            qualitative_risk_adjustment -= 0.20
        elif factory_utilization < 60:
            qualitative_flags.append(f"LOW_UTILIZATION: Factory at {factory_utilization}% capacity")
            qualitative_risk_adjustment -= 0.10
        elif factory_utilization > 85:
            qualitative_risk_adjustment += 0.10

        if management_transparency < 0.3:
            qualitative_flags.append("POOR_TRANSPARENCY: Management evasive / refused to share key docs")
            qualitative_risk_adjustment -= 0.15
        elif management_transparency > 0.8:
            qualitative_risk_adjustment += 0.05

        if collateral_quality < 0.4:
            qualitative_flags.append("POOR_COLLATERAL: Collateral value or quality inadequate")
            qualitative_risk_adjustment -= 0.10

        if observations:
            # Scan free-text observations for red flags
            obs_lower = observations.lower()
            obs_risk_kw = [
                "empty", "locked", "abandoned", "no workers", "no stock",
                "refused", "incomplete records", "missing documents", "evasive",
                "shell", "benami",
            ]
            found = [kw for kw in obs_risk_kw if kw in obs_lower]
            if found:
                qualitative_flags.append(f"SITE_VISIT_RED_FLAGS: {', '.join(found)}")
                qualitative_risk_adjustment -= 0.10 * len(found)
            qualitative_flags.append(f"OFFICER_NOTES: {observations}")

        return {
            "factory_utilization": factory_utilization,
            "management_transparency": management_transparency,
            "collateral_quality": collateral_quality,
            "qualitative_risk_adjustment": round(qualitative_risk_adjustment, 3),
            "qualitative_flags": qualitative_flags,
            "site_visit_completed": True,
        }

    # ----------------------------
    # LLM-Powered Research Analysis
    # ----------------------------
    def llm_analyse_research(self, company_name: str, research_data: dict) -> str:
        """
        Sends all collected research data to the LLM and gets a
        structured risk-assessment narrative.
        """
        headlines = research_data.get("negative_headlines", [])
        cases = research_data.get("case_snippets", [])
        sector = research_data.get("sector_outlook", "STABLE")
        neg_count = research_data.get("negative_news_count", 0)
        active_lit = research_data.get("active_cases", 0)
        flags = (
            research_data.get("sector_flags", [])
            + research_data.get("director_flags", [])
            + research_data.get("legal_flags", [])
            + research_data.get("qualitative_flags", [])
        )
        factory = research_data.get("factory_utilization", "N/A")
        transparency = research_data.get("management_transparency", "N/A")
        collateral = research_data.get("collateral_quality", "N/A")

        prompt = f"""You are a senior credit analyst at an Indian bank.
Analyse the following secondary and primary research for "{company_name}" and produce a concise
risk-assessment narrative (max 250 words). Highlight the TOP 3 risks and TOP 3 positives.

DATA COLLECTED:
- Sector Outlook        : {sector}
- Negative News Articles: {neg_count}
- Headlines             : {'; '.join(headlines[:5]) if headlines else 'None found'}
- Active Court Cases    : {active_lit}
- Case Titles           : {'; '.join(cases[:3]) if cases else 'None found'}
- Factory Utilization   : {factory}%
- Management Transparency: {transparency}/1.0
- Collateral Quality    : {collateral}/1.0
- Risk Flags            : {'; '.join(flags) if flags else 'None'}

Respond in this exact format:
RISK ASSESSMENT:
<paragraph>

TOP 3 RISKS:
1. ...
2. ...
3. ...

TOP 3 POSITIVES:
1. ...
2. ...
3. ...

OVERALL RISK RATING: <LOW / MODERATE / HIGH / VERY HIGH>
"""

        print("  \U0001f916 LLM analysing research findings...")
        return ask_llm(prompt)

    # ----------------------------
    # Main Runner
    # ----------------------------
    def run(self, company_name: str, officer_notes: Dict = None) -> Dict:
        if officer_notes is None:
            officer_notes = {}

        news = self.fetch_news_and_sector_data(company_name)
        mca = self.fetch_mca_data(company_name)
        legal = self.fetch_legal_cases(company_name)
        qualitative = self.integrate_primary_insights(officer_notes)

        # Merge all research into one dict
        research_data = {
            **news,
            **mca,
            **legal,
            **qualitative,
        }

        # LLM analysis of all collected research
        llm_analysis = self.llm_analyse_research(company_name, research_data)

        return {
            "research_data": {
                **research_data,
                "llm_research_analysis": llm_analysis,
            }
        }
