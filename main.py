# main.py - Credit Appraisal System

"""
HOW TO INPUT DATA
=================

1. STRUCTURED DATA (GST / ITR / Bank Statements)
   Pass as Python dicts OR as file paths (.json / .csv / .xlsx):

   gst_data  = r"C:/docs/gst_data.json"         # or a dict
   itr_data  = r"C:/docs/itr_data.json"         # or a dict
   bank_data = r"C:/docs/bank_statements.json"   # or a dict

   Expected JSON keys:
     gst_data  : { "gstr_3b_turnover": 5000000, "gstr_2a_turnover": 4900000 }
     itr_data  : { "declared_income": 4800000, "tax_paid": 600000 }
     bank_data : { "monthly_credits": [400000, 420000, ...], "cheque_bounces": 0 }

2. UNSTRUCTURED DOCUMENTS (PDFs)
   Pass a list of absolute file paths to any PDFs:

   document_paths = [
       r"C:/docs/annual_report_2024.pdf",
       r"C:/docs/financial_statements.pdf",
       r"C:/docs/board_minutes.pdf",
       r"C:/docs/crisil_rating_report.pdf",
       r"C:/docs/shareholding_pattern.pdf",
       r"C:/docs/bank_sanction_letter.pdf",
   ]

   The system will:
     â€¢ Extract text automatically (pdfplumber for digital PDFs)
     â€¢ Fall back to OCR (pytesseract) for scanned / image PDFs
     â€¢ Scan for risk keywords (fraud, insolvency, winding up, etc.)
     â€¢ Extract key financial figures (turnover, debt, liabilities)

3. OFFICER NOTES (Site Visit / Due Diligence)
   officer_notes = {
       "factory_utilization":     85,    # 0â€“100 %
       "management_transparency": 0.9,   # 0.0â€“1.0
       "collateral_quality":      0.85,  # 0.0â€“1.0
       "observations": "Factory running at full capacity. Books shared promptly.",
   }

4. RESEARCH AGENT
   Just pass the company name â€“ it crawls the live web:
     â€¢ DuckDuckGo search for negative news
     â€¢ Google News RSS for sector headlines
     â€¢ Indiankanoon.org for court cases
     â€¢ MCA portal signals (via DDG site: search)
"""

import json
from data_ingestor import DataIngestor
from research_agent import ResearchAgent
from recommendation_engine import RecommendationEngine
from logic_explainer import explain_score, explain_with_llm


def print_section(title):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80 + "\n")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# INTERACTIVE MODE  â€“ run when you want to appraise a real company
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def interactive_mode():
    print_section("CREDIT APPRAISAL SYSTEM â€“ INTERACTIVE MODE")

    company_name = input("Enter Company Name: ").strip()
    if not company_name:
        print("Company name cannot be empty.")
        return

    print("\nâ”€â”€ Structured Data â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
    print("Enter values manually or type a file path (.json/.csv/.xlsx)")

    def _get_input(prompt, default=0, as_float=False):
        val = input(f"  {prompt} [{default}]: ").strip()
        if not val:
            return default
        try:
            return float(val) if as_float else int(val)
        except ValueError:
            return val   # return as string (file path)

    gst_3b   = _get_input("GSTR-3B Turnover (â‚¹)", 0)
    gst_2a   = _get_input("GSTR-2A Turnover (â‚¹)", 0)
    gst_data = {"gstr_3b_turnover": gst_3b, "gstr_2a_turnover": gst_2a}

    declared = _get_input("ITR Declared Income (â‚¹)", 0)
    tax_paid = _get_input("ITR Tax Paid (â‚¹)", 0)
    itr_data = {"declared_income": declared, "tax_paid": tax_paid}

    credits_raw = input("  Monthly Bank Credits â€“ 12 values comma-separated (â‚¹): ").strip()
    monthly_credits = [float(x.strip()) for x in credits_raw.split(",") if x.strip()] if credits_raw else []
    bounces = _get_input("Cheque Bounces (count)", 0)
    bank_data = {"monthly_credits": monthly_credits, "cheque_bounces": bounces}

    print("\nâ”€â”€ Documents (PDFs) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
    print("  Enter PDF file paths one per line. Press ENTER on empty line when done.")
    document_paths = []
    while True:
        p = input("  PDF path (or ENTER to finish): ").strip().strip('"')
        if not p:
            break
        document_paths.append(p)

    print("\nâ”€â”€ Site Visit / Officer Notes â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
    utilization    = _get_input("Factory Utilization %", 50)
    transparency   = _get_input("Management Transparency (0.0â€“1.0)", 0.5, as_float=True)
    collateral     = _get_input("Collateral Quality (0.0â€“1.0)", 0.5, as_float=True)
    observations   = input("  Site Visit Observations: ").strip()

    officer_notes = {
        "factory_utilization":     utilization,
        "management_transparency": transparency,
        "collateral_quality":      collateral,
        "observations":            observations,
    }

    _run_appraisal(company_name, gst_data, itr_data, bank_data, document_paths, officer_notes)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DEMO CASES  â€“ showcases with built-in data (no file input needed)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def demo_case_1_strong():
    """Strong profile â†’ Full approval"""
    print_section("DEMO CASE 1: STRONG FINANCIAL PROFILE")

    gst_data  = {"gstr_3b_turnover": 5_000_000, "gstr_2a_turnover": 4_900_000}
    itr_data  = {"declared_income":  4_800_000, "tax_paid": 600_000}
    bank_data = {
        "monthly_credits": [400_000, 420_000, 380_000, 450_000, 440_000, 410_000,
                             430_000, 420_000, 410_000, 440_000, 450_000, 420_000],
        "cheque_bounces": 0,
    }
    officer_notes = {
        "factory_utilization":     85,
        "management_transparency": 0.9,
        "collateral_quality":      0.85,
        "observations": "Well-maintained factory. Management shared all records promptly.",
    }
    _run_appraisal("TechCorp Industries Pvt Ltd",
                   gst_data, itr_data, bank_data, [], officer_notes)


def demo_case_2_risky():
    """Risky profile â†’ Limit cut or rejection"""
    print_section("DEMO CASE 2: RISKY FINANCIAL PROFILE")

    gst_data  = {"gstr_3b_turnover": 2_000_000, "gstr_2a_turnover": 1_500_000}
    itr_data  = {"declared_income":  1_200_000, "tax_paid": 20_000}
    bank_data = {
        "monthly_credits": [50_000, 40_000, 60_000, 45_000, 55_000, 48_000,
                             42_000, 51_000, 49_000, 53_000, 47_000, 50_000],
        "cheque_bounces": 12,
    }
    officer_notes = {
        "factory_utilization":     35,
        "management_transparency": 0.3,
        "collateral_quality":      0.4,
        "observations": "Factory found empty. Management refused to share books. Locks on storage.",
    }
    _run_appraisal("Distressed Manufacturing Co",
                   gst_data, itr_data, bank_data, [], officer_notes)


def demo_case_3_moderate():
    """Moderate profile â†’ Conditional approval"""
    print_section("DEMO CASE 3: MODERATE FINANCIAL PROFILE")

    gst_data  = {"gstr_3b_turnover": 3_500_000, "gstr_2a_turnover": 3_300_000}
    itr_data  = {"declared_income":  3_200_000, "tax_paid": 320_000}
    bank_data = {
        "monthly_credits": [250_000, 270_000, 240_000, 280_000, 260_000, 250_000,
                             270_000, 260_000, 250_000, 280_000, 270_000, 260_000],
        "cheque_bounces": 2,
    }
    officer_notes = {
        "factory_utilization":     65,
        "management_transparency": 0.65,
        "collateral_quality":      0.60,
        "observations": "Factory operating at reasonable capacity. Management cooperative.",
    }
    _run_appraisal("MidSize Enterprises Ltd",
                   gst_data, itr_data, bank_data, [], officer_notes)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# CORE PIPELINE
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def _run_appraisal(company_name, gst_data, itr_data, bank_data, document_paths, officer_notes):
    print(f"Company: {company_name}\n")

    # â”€â”€ 1. Data Ingestor â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    ingestor = DataIngestor()
    ingested = ingestor.run(gst_data, itr_data, bank_data, document_paths)
    fin = ingested["financial_data"]

    print("ðŸ“Š FINANCIAL SUMMARY:")
    print(f"  â€¢ GST Turnover         : â‚¹{fin['gst_turnover']:>14,.2f}")
    print(f"  â€¢ GST-ITR Mismatch     : {fin['gstr_2a_vs_3b_mismatch']}%")
    print(f"  â€¢ Declared Income      : â‚¹{fin['declared_income']:>14,.2f}")
    print(f"  â€¢ Avg Monthly Credits  : â‚¹{fin['avg_monthly_credits']:>14,.2f}")
    print(f"  â€¢ Cheque Bounces       : {fin['cheque_bounces']}")
    print(f"  â€¢ Circular Trading     : {fin['circular_trading_detected']}")
    print(f"  â€¢ Documents Parsed     : {fin['documents_processed']}")
    if fin['documents_processed'] > 0:
        print(f"  â€¢ OCR Confidence       : {fin['ocr_confidence_score']:.0%}")
        if fin.get('doc_extracted_turnover'):
            print(f"  â€¢ PDF Extracted Turnover: â‚¹{fin['doc_extracted_turnover']:,.2f}")
    _print_flags("Financial Flags", fin.get("gst_flags", []) + fin.get("itr_flags", [])
                 + fin.get("bank_flags", []) + fin.get("document_flags", []))

    # â”€â”€ 2. Research Agent â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    print("\nðŸ” LIVE WEB RESEARCH:")
    research = ResearchAgent()
    research_data = research.run(company_name, officer_notes)
    res = research_data["research_data"]

    print(f"  â€¢ Sector Outlook       : {res['sector_outlook']}")
    print(f"  â€¢ Negative News Count  : {res['negative_news_count']}")
    if res.get("negative_headlines"):
        for h in res["negative_headlines"][:3]:
            print(f"    â€“ {h}")
    print(f"  â€¢ Active Legal Cases   : {res['active_cases']}  (Indiankanoon)")
    if res.get("case_snippets"):
        for s in res["case_snippets"][:2]:
            print(f"    â€“ {s}")
    print(f"  â€¢ Factory Utilization  : {res['factory_utilization']}%")
    print(f"  â€¢ Mgmt Transparency    : {res['management_transparency']:.1f}/1.0")
    _print_flags("Research Flags",
                 res.get("sector_flags", []) + res.get("director_flags", [])
                 + res.get("legal_flags", []) + res.get("qualitative_flags", []))
    # Show LLM research analysis if available
    llm_research = res.get("llm_research_analysis", "")
    if llm_research and not llm_research.startswith("[LLM"):
        print("\n🤖 LLM RESEARCH ANALYSIS:")
        for line in llm_research.strip().split("\n"):
            print(f"  {line}")
    elif llm_research.startswith("[LLM"):
        print(f"\n⚠️  {llm_research}")
    # â”€â”€ 3. Recommendation Engine â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    engine = RecommendationEngine()
    result = engine.run(ingested, research_data, company_name)

    sb = result["score_breakdown"]
    print("\nðŸ’° CREDIT SCORE BREAKDOWN:")
    print(f"  â€¢ Financial Strength   : {sb['financial_strength']:.3f}  (weight 30%)")
    print(f"  â€¢ Cashflow Stability   : {sb['cashflow_stability']:.3f}  (weight 25%)")
    print(f"  â€¢ Litigation Risk      : {sb['litigation_penalty']:.3f}  (weight 20%)")
    print(f"  â€¢ Sector Outlook       : {sb['sector_penalty']:.3f}  (weight 15%)")
    print(f"  â€¢ Qualitative Adjust   : {sb['qualitative_adjustment']:.3f}  (weight 10%)")
    print(f"\n  â–¶  FINAL CREDIT SCORE  : {result['final_credit_score']:.3f} / 1.0")

    status_icon = {"Approve": "âœ…", "Approve with conditions": "ðŸŸ¡",
                   "Reduce limit": "ðŸŸ ", "Reject": "âŒ"}.get(result["decision"], "â“")
    print(f"\n{status_icon} DECISION: {result['decision']}")
    print(f"  â€¢ Recommended Limit    : â‚¹{result['recommended_limit']:,.2f}")
    if result["interest_rate"]:
        print(f"  â€¢ Interest Rate        : {result['interest_rate']}%")
    print("\nðŸ“‹ RATIONALE:")
    for i, exp in enumerate(result["explanation"], 1):
        print(f"  {i}. {exp}")
    # LLM recommendation narrative
    llm_rec = result.get("llm_recommendation", "")
    if llm_rec and not llm_rec.startswith("[LLM"):
        print("\n🤖 LLM RECOMMENDATION:")
        for line in llm_rec.strip().split("\n"):
            print(f"  {line}")

    # Logic explainer
    print("\n📖 SCORE EXPLANATION:")
    print(explain_score(result))
    print(f"\nðŸ“„ CAM GENERATED: {result['cam_generated']}")


def _print_flags(label, flags):
    if flags:
        print(f"  âš ï¸  {label}:")
        for f in flags:
            print(f"    â€“ {f}")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# ENTRY POINT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
def main():
    print("\nâ•”" + "=" * 78 + "â•—")
    print("â•‘" + "  CREDIT APPRAISAL SYSTEM  â€“  India Loan Approval".center(78) + "â•‘")
    print("â•š" + "=" * 78 + "â•")

    print("\nSelect mode:")
    print("  1. Run demo cases (no real data needed)")
    print("  2. Interactive mode (enter your company data)")

    choice = input("\nEnter choice [1/2, default=1]: ").strip()

    if choice == "2":
        interactive_mode()
    else:
        print("\nRunning demo cases with built-in sample data...")
        print("NOTE: Web search will run live â€“ requires internet connection.\n")
        demo_case_1_strong()
        demo_case_2_risky()
        demo_case_3_moderate()

        print_section("ALL DEMO CASES COMPLETED")
        print("âœ… Three CAM Word documents generated.")
        print("ðŸ“Œ To appraise a real company, re-run and choose option 2.")


if __name__ == "__main__":
    main()

