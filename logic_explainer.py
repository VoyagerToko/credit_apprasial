# logic_explainer.py
"""
Provides both static documentation AND LLM-powered explanations
of the credit scoring model and its decisions.
"""

from typing import Dict
from llm_helper import ask_llm


CREDIT_SCORING_LOGIC = """
CREDIT SCORING MODEL OVERVIEW

The final credit score is computed using a weighted rule-based model:

Final Score =
    30% Financial Strength
    25% Cashflow Stability
    20% Litigation Risk
    15% Sector Outlook
    10% Qualitative Adjustment

-----------------------------------------------------

FINANCIAL STRENGTH
- Based on GST turnover consistency
- ITR declared income validation
- Debt obligations
- Related party exposure

CASHFLOW STABILITY
- Average monthly bank credits
- Circular trading detection
- Cheque bounce frequency

LITIGATION PENALTY
- Active court cases
- MCA director disqualification
- Charges on assets

SECTOR PENALTY
- RBI regulatory tightening
- Sector downturn signals
- Negative news density

QUALITATIVE ADJUSTMENT
- Factory utilization %
- Management transparency
- Site visit observations

-----------------------------------------------------

DECISION THRESHOLDS

Score > 0.75:
    Approve full limit

Score 0.60 – 0.75:
    Approve with conditions

Score 0.45 – 0.60:
    Reduce limit

Score < 0.45:
    Reject

-----------------------------------------------------

LIMIT CALCULATION

Base Limit = Avg Monthly Cashflow × 6

Risk Adjustments:
- High litigation: Reduce by 50%
- GST mismatch > 20%: Reduce by 30%
- Low factory utilization: Reduce by 20%

-----------------------------------------------------

INTEREST RATE

Base Rate = 9.0%

Risk Premium = (1 - Final Score) × 5

Final Rate = Base Rate + Risk Premium

-----------------------------------------------------

EXPLAINABILITY

Each recommendation includes:
- Score breakdown
- Risk flags
- Decision trace
- Data sources

The model is deterministic and auditable.
No black-box neural networks are used in the base version.
"""


def explain_score(result: Dict) -> str:
    """
    Given the output of RecommendationEngine.run(), returns a
    human-readable explanation of how the score was computed.
    Works without LLM (rule-based explanation).
    """
    sb = result.get("score_breakdown", {})
    score = result.get("final_credit_score", 0)
    decision = result.get("decision", "Unknown")

    lines = [
        "SCORE EXPLANATION",
        "=" * 50,
        "",
        f"Final Credit Score: {score:.3f} / 1.0",
        f"Decision: {decision}",
        "",
        "Component Breakdown:",
        f"  Financial Strength   : {sb.get('financial_strength', 0):.3f}  × 30% = {sb.get('financial_strength', 0) * 0.30:.3f}",
        f"  Cashflow Stability   : {sb.get('cashflow_stability', 0):.3f}  × 25% = {sb.get('cashflow_stability', 0) * 0.25:.3f}",
        f"  Litigation Risk      : {sb.get('litigation_penalty', 0):.3f}  × 20% = {sb.get('litigation_penalty', 0) * 0.20:.3f}",
        f"  Sector Outlook       : {sb.get('sector_penalty', 0):.3f}  × 15% = {sb.get('sector_penalty', 0) * 0.15:.3f}",
        f"  Qualitative Adjust   : {sb.get('qualitative_adjustment', 0):.3f}  × 10% = {sb.get('qualitative_adjustment', 0) * 0.10:.3f}",
        "",
        "Decision Thresholds:",
    ]

    if score > 0.75:
        lines.append("  ✅ Score > 0.75 → Approve full limit")
    elif score >= 0.60:
        lines.append("  🟡 Score 0.60–0.75 → Approve with conditions")
    elif score >= 0.45:
        lines.append("  🟠 Score 0.45–0.60 → Reduce limit")
    else:
        lines.append("  ❌ Score < 0.45 → Reject")

    if result.get("interest_rate"):
        risk_premium = (1 - score) * 5
        lines.extend([
            "",
            "Interest Rate Calculation:",
            f"  Base Rate      : 9.00%",
            f"  Risk Premium   : (1 - {score:.3f}) × 5 = {risk_premium:.2f}%",
            f"  Final Rate     : {result['interest_rate']}%",
        ])

    return "\n".join(lines)


def explain_with_llm(result: Dict, company_name: str = "the company") -> str:
    """
    Uses the LLM to produce a conversational, non-technical explanation
    of the credit decision — suitable for presenting to borrowers or
    non-technical stakeholders.
    """
    sb = result.get("score_breakdown", {})
    score = result.get("final_credit_score", 0)
    decision = result.get("decision", "Unknown")
    limit = result.get("recommended_limit", 0)
    rate = result.get("interest_rate", "N/A")
    explanations = result.get("explanation", [])

    prompt = f"""You are explaining a credit decision to a non-technical bank customer in India.
The decision was made for "{company_name}". Explain it clearly and professionally in 150 words.

DECISION DATA:
- Final Credit Score: {score:.3f} / 1.0
- Decision: {decision}
- Recommended Limit: ₹{limit:,.0f}
- Interest Rate: {rate}%
- Score Components:
    Financial Strength : {sb.get('financial_strength', 0):.3f} (weight 30%)
    Cashflow Stability : {sb.get('cashflow_stability', 0):.3f} (weight 25%)
    Litigation Risk    : {sb.get('litigation_penalty', 0):.3f} (weight 20%)
    Sector Outlook     : {sb.get('sector_penalty', 0):.3f} (weight 15%)
    Qualitative        : {sb.get('qualitative_adjustment', 0):.3f} (weight 10%)
- Rationale: {'; '.join(explanations)}

Explain what factors drove the decision, what the borrower can do to improve, and any conditions.
Use professional but accessible language."""

    return ask_llm(prompt)


# ── Quick self-test ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(CREDIT_SCORING_LOGIC)
    # Test with sample data
    sample = {
        "score_breakdown": {
            "financial_strength": 0.85,
            "cashflow_stability": 0.75,
            "litigation_penalty": 0.90,
            "sector_penalty": 0.70,
            "qualitative_adjustment": 0.60,
        },
        "final_credit_score": 0.795,
        "decision": "Approve",
        "recommended_limit": 2400000,
        "interest_rate": 10.03,
        "explanation": ["Strong credit profile with score 0.795. Full limit approved."],
    }
    print("\n" + explain_score(sample))
    print("\n--- LLM Explanation ---")
    print(explain_with_llm(sample, "TechCorp Industries Pvt Ltd"))