# recommendation_engine.py

from typing import Dict
from datetime import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from llm_helper import ask_llm


class RecommendationEngine:
    def __init__(self):
        self.base_rate = 9.0
        self.weights = {
            "financial_strength": 0.30,
            "cashflow_stability": 0.25,
            "litigation_penalty": 0.20,
            "sector_penalty": 0.15,
            "qualitative_adjustment": 0.10
        }

    # ----------------------------
    # Scoring Logic
    # ----------------------------
    def compute_credit_score(self, financial_data: Dict, research_data: Dict) -> Dict:
        """
        Combines structured, unstructured and research inputs
        into a transparent weighted score.
        """

        score_breakdown = {
            "financial_strength": self._score_financial_strength(financial_data),
            "cashflow_stability": self._score_cashflow_stability(financial_data),
            "litigation_penalty": self._score_litigation_risk(research_data),
            "sector_penalty": self._score_sector_risk(research_data),
            "qualitative_adjustment": research_data.get("qualitative_risk_adjustment", 0.0)
        }

        # Clamp scores between 0 and 1
        for key in score_breakdown:
            score_breakdown[key] = max(0.0, min(1.0, score_breakdown[key]))

        # Calculate weighted final score
        final_score = sum(
            score_breakdown[key] * self.weights[key] 
            for key in self.weights
        )

        return {
            "score_breakdown": score_breakdown,
            "final_credit_score": round(final_score, 3),
            "weights_used": self.weights
        }

    def _score_financial_strength(self, financial_data: Dict) -> float:
        """
        Score based on GST consistency, ITR validation, debt levels.
        """
        score = 0.5
        
        # GST turnover indicator
        gst_turnover = financial_data.get("gst_turnover", 0)
        if gst_turnover > 0:
            score += 0.25
        
        # GST-ITR mismatch penalty
        gst_mismatch = financial_data.get("gstr_2a_vs_3b_mismatch", 0)
        if gst_mismatch < 10:
            score += 0.15
        elif gst_mismatch > 20:
            score -= 0.15
        
        # ITR declared income
        declared_income = financial_data.get("declared_income", 0)
        if declared_income > gst_turnover * 0.9:  # Income roughly matches turnover
            score += 0.10
        
        # Tax compliance
        tax_paid = financial_data.get("tax_paid", 0)
        if tax_paid > 0 and declared_income > 0:
            score += 0.05
        
        return score

    def _score_cashflow_stability(self, financial_data: Dict) -> float:
        """
        Score based on bank credits, cheque bounces, circular trading.
        """
        score = 0.5
        
        # Average monthly credits
        avg_credits = financial_data.get("avg_monthly_credits", 0)
        if avg_credits > 100000:
            score += 0.25
        elif avg_credits > 50000:
            score += 0.15
        
        # Cheque bounce penalties
        bounces = financial_data.get("cheque_bounces", 0)
        if bounces == 0:
            score += 0.10
        elif bounces > 5:
            score -= 0.20
        
        # Circular trading detection
        if not financial_data.get("circular_trading_detected", False):
            score += 0.15
        else:
            score -= 0.30
        
        return score

    def _score_litigation_risk(self, research_data: Dict) -> float:
        """
        Score based on active court cases and legal flags.
        Higher score = lower litigation risk.
        """
        score = 1.0  # Start with perfect score
        
        active_cases = research_data.get("active_cases", 0)
        
        if active_cases == 0:
            return 1.0
        elif active_cases <= 3:
            score -= 0.15
        elif active_cases <= 7:
            score -= 0.35
        else:
            score -= 0.60
        
        # Check for director disqualification flags
        if research_data.get("director_flags"):
            score -= 0.15
        
        # Asset charges
        if research_data.get("asset_charges_detected", False):
            score -= 0.20
        
        return max(0.0, score)

    def _score_sector_risk(self, research_data: Dict) -> float:
        """
        Score based on sector outlook and negative news.
        """
        score = 0.8  # Base positive assumption
        
        outlook = research_data.get("sector_outlook", "STABLE")
        
        if outlook == "STABLE":
            score = 0.8
        elif outlook == "POSITIVE":
            score = 0.95
        elif outlook == "NEGATIVE":
            score = 0.4
        elif outlook == "DISTRESSED":
            score = 0.1
        
        # Negative news penalty
        negative_news = research_data.get("negative_news_count", 0)
        score -= min(0.3, negative_news * 0.05)
        
        return max(0.0, score)

    # ----------------------------
    # Decision Logic
    # ----------------------------
    def determine_limit_and_pricing(self, score: float, financial_data: Dict) -> Dict:
        """
        Makes approval decision and calculates limit and interest rate.
        """
        decision = "Reject"
        recommended_limit = 0
        interest_rate = None
        explanation = []

        avg_monthly_credit = financial_data.get("avg_monthly_credits", 0)
        base_limit = avg_monthly_credit * 6

        # Decision thresholds as per logic_explainer
        if score > 0.75:
            decision = "Approve"
            recommended_limit = base_limit
            explanation.append(f"Strong credit profile with score {score:.3f}. Full limit approved.")
        elif score >= 0.60:
            decision = "Approve with conditions"
            recommended_limit = base_limit * 0.75
            explanation.append(f"Acceptable profile (score {score:.3f}). Limit reduced by 25% pending additional collateral.")
        elif score >= 0.45:
            decision = "Reduce limit"
            recommended_limit = base_limit * 0.50
            explanation.append(f"Moderate risk profile (score {score:.3f}). Limit restricted to 50%.")
        else:
            decision = "Reject"
            recommended_limit = 0
            explanation.append(f"High-risk profile (score {score:.3f}). Application rejected.")

        # Apply risk adjustments
        gst_mismatch = financial_data.get("gstr_2a_vs_3b_mismatch", 0)
        if gst_mismatch > 20:
            recommended_limit *= 0.70
            explanation.append(f"GST mismatch of {gst_mismatch}% detected. Limit reduced by 30%.")

        if financial_data.get("circular_trading_detected", False):
            recommended_limit *= 0.50
            explanation.append("Circular trading detected. Limit reduced by 50%.")

        cheque_bounces = financial_data.get("cheque_bounces", 0)
        if cheque_bounces > 10:
            recommended_limit *= 0.75
            explanation.append(f"High cheque bounce rate ({cheque_bounces}). Limit reduced by 25%.")

        # Calculate interest rate
        if decision != "Reject":
            risk_premium = (1 - score) * 5
            interest_rate = self.base_rate + risk_premium
            interest_rate = round(interest_rate, 2)
            explanation.append(f"Interest rate: {interest_rate}% (Base: {self.base_rate}% + Risk premium: {round(risk_premium, 2)}%)")

        return {
            "decision": decision,
            "recommended_limit": round(recommended_limit, 2),
            "interest_rate": interest_rate,
            "explanation": explanation,
            "decision_date": datetime.now().isoformat()
        }

    # ----------------------------
    # CAM Generator
    # ----------------------------
    def llm_generate_narrative(self, full_data: Dict, decision_data: Dict, company_name: str) -> str:
        """
        Uses the LLM to produce a professional credit-analysis narrative
        for the CAM document.
        """
        financial = full_data.get("financial_data", {})
        research = full_data.get("research_data", {})

        prompt = f"""You are a senior credit analyst writing the narrative section of a Credit Appraisal Memo (CAM)
for "{company_name}" at an Indian bank. Write a professional 200-word narrative covering:

1. Financial health (GST turnover ₹{financial.get('gst_turnover',0):,.0f}, declared income ₹{financial.get('declared_income',0):,.0f},
   avg monthly credits ₹{financial.get('avg_monthly_credits',0):,.0f}, cheque bounces: {financial.get('cheque_bounces',0)})
2. Risk profile (sector outlook: {research.get('sector_outlook','N/A')}, active court cases: {research.get('active_cases',0)},
   negative news: {research.get('negative_news_count',0)})
3. Qualitative assessment (factory utilization: {research.get('factory_utilization','N/A')}%,
   management transparency: {research.get('management_transparency','N/A')}/1.0)
4. Final recommendation: {decision_data.get('decision','Pending')} with limit ₹{decision_data.get('recommended_limit',0):,.0f}
   at {decision_data.get('interest_rate','N/A')}% interest rate.

Risk flags: {', '.join(financial.get('gst_flags',[]) + financial.get('bank_flags',[]) + research.get('legal_flags',[]))}

Write in formal banking language. Be specific with numbers. End with a clear recommendation."""

        print("  🤖 LLM generating CAM narrative...")
        return ask_llm(prompt)

    def generate_cam(self, full_data: Dict, decision_data: Dict, company_name: str = "Company", output_path: str = None):
        """
        Generates structured Credit Appraisal Memo (Word document).
        """
        if output_path is None:
            output_path = f"CAM_{company_name.replace(' ', '_')}.docx"

        doc = Document()

        # Title
        title = doc.add_heading('CREDIT APPRAISAL MEMO (CAM)', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Company info
        doc.add_heading('1. COMPANY INFORMATION', level=1)
        doc.add_paragraph(f"Company Name: {company_name}")
        doc.add_paragraph(f"Appraisal Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        # Five Cs of Credit
        doc.add_heading('2. FIVE FACTORS OF CREDIT ANALYSIS', level=1)

        doc.add_heading('2.1 CHARACTER (Integrity & Track Record)', level=2)
        financial = full_data.get("financial_data", {})
        gst_flags = financial.get("gst_flags", [])
        itr_flags = financial.get("itr_flags", [])
        doc.add_paragraph("GST Compliance:")
        for flag in gst_flags if gst_flags else ["No flags - Good compliance"]:
            doc.add_paragraph(flag, style='List Bullet')
        doc.add_paragraph("ITR Compliance:")
        for flag in itr_flags if itr_flags else ["No flags - Good compliance"]:
            doc.add_paragraph(flag, style='List Bullet')

        doc.add_heading('2.2 CAPACITY (Ability to Generate Cashflow)', level=2)
        doc.add_paragraph(f"Average Monthly Credits: ₹{financial.get('avg_monthly_credits', 0):,.2f}")
        doc.add_paragraph(f"Monthly Variance: {financial.get('monthly_variance', 0):,.2f}")
        bank_flags = financial.get("bank_flags", [])
        for flag in bank_flags if bank_flags else ["Stable cashflow pattern"]:
            doc.add_paragraph(flag, style='List Bullet')

        doc.add_heading('2.3 CAPITAL (Equity & Net Worth)', level=2)
        doc.add_paragraph(f"Declared Income (from ITR): ₹{financial.get('declared_income', 0):,.2f}")
        doc.add_paragraph(f"GST Turnover: ₹{financial.get('gst_turnover', 0):,.2f}")

        doc.add_heading('2.4 COLLATERAL (Security & Pledge)', level=2)
        research = full_data.get("research_data", {})
        collateral_quality = research.get("collateral_quality", 0.5)
        doc.add_paragraph(f"Collateral Quality Score: {collateral_quality}/1.0")
        doc.add_paragraph(f"Factory Utilization: {research.get('factory_utilization', 50)}%")

        doc.add_heading('2.5 CONDITIONS (Market & Regulatory Factors)', level=2)
        doc.add_paragraph(f"Sector Outlook: {research.get('sector_outlook', 'STABLE')}")
        doc.add_paragraph(f"Active Legal Cases: {research.get('active_cases', 0)}")
        doc.add_paragraph(f"Negative News Articles: {research.get('negative_news_count', 0)}")

        # Credit Score
        doc.add_heading('3. CREDIT SCORING & DECISION', level=1)
        doc.add_paragraph(f"Final Credit Score: {full_data.get('final_credit_score', 0):.3f}/1.0")
        doc.add_paragraph(f"Decision: {decision_data.get('decision', 'Pending')}")
        if decision_data.get('interest_rate'):
            doc.add_paragraph(f"Interest Rate: {decision_data.get('interest_rate')}%")
        doc.add_paragraph(f"Recommended Limit: ₹{decision_data.get('recommended_limit', 0):,.2f}")

        doc.add_heading('4. DECISION RATIONALE', level=1)
        for explanation in decision_data.get('explanation', []):
            doc.add_paragraph(explanation, style='List Bullet')

        doc.add_heading('5. KEY RISK FLAGS', level=1)
        all_flags = (gst_flags + itr_flags + bank_flags + 
                     research.get('legal_flags', []) + 
                     research.get('qualitative_flags', []))
        if all_flags:
            for flag in all_flags:
                doc.add_paragraph(flag, style='List Bullet')
        else:
            doc.add_paragraph("No major risk flags identified.")

        # LLM-generated narrative
        doc.add_heading('6. ANALYST NARRATIVE (AI-GENERATED)', level=1)
        llm_narrative = self.llm_generate_narrative(full_data, decision_data, company_name)
        doc.add_paragraph(llm_narrative)

        # LLM research analysis (if available)
        llm_research = research.get("llm_research_analysis", "")
        if llm_research and not llm_research.startswith("[LLM"):
            doc.add_heading('7. RESEARCH ANALYSIS (AI-GENERATED)', level=1)
            doc.add_paragraph(llm_research)

        # Save document
        doc.save(output_path)
        return output_path

    # ----------------------------
    # Main Runner
    # ----------------------------
    def run(self, ingested_data: Dict, research_data: Dict, company_name: str = "Company") -> Dict:

        financial = ingested_data.get("financial_data", {})
        research = research_data.get("research_data", {})

        scoring = self.compute_credit_score(financial, research)

        decision = self.determine_limit_and_pricing(
            scoring["final_credit_score"],
            financial
        )

        cam_path = self.generate_cam(
            {"financial_data": financial, "research_data": research},
            decision,
            company_name
        )

        # LLM-generated recommendation summary
        llm_narrative = self.llm_generate_narrative(
            {"financial_data": financial, "research_data": research},
            decision,
            company_name,
        )

        return {
            **scoring,
            **decision,
            "cam_generated": cam_path,
            "llm_recommendation": llm_narrative,
        }