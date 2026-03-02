# Credit Appraisal System for Loan Approval in India

A comprehensive, **explainable AI system** for evaluating creditworthiness and recommending loan amounts and interest rates for Indian companies. Combines a **transparent, rule-based scoring engine** with **LLM-powered analysis** (Ollama / HuggingFace).

---

## Architecture

```
main.py  (Interactive + Demo modes)
   |
   +-- data_ingestor.py      PDF/CSV/JSON parsing, OCR, financial extraction
   +-- research_agent.py     Web crawling (DDG, Google News, Legal) + LLM analysis
   +-- recommendation_engine Scoring, decision, CAM Word doc + LLM narratives
   +-- logic_explainer.py    Rule-based + LLM explanations
   +-- llm_helper.py         Ollama wrapper (swap to HuggingFace here only)
```

| File | Purpose |
|------|---------|
| `data_ingestor.py` | Parses GST/ITR/Bank dicts + PDF documents (pdfplumber + OCR) |
| `research_agent.py` | Live web crawling (DDG, Google News, Indiankanoon, MCA) + LLM risk analysis |
| `recommendation_engine.py` | Weighted scoring, decision logic, CAM Word doc generation + LLM narratives |
| `logic_explainer.py` | Rule-based + LLM-powered explanations of the scoring model |
| `llm_helper.py` | Thin wrapper around Ollama API (swap to HuggingFace by editing this one file) |
| `main.py` | Entry point - interactive mode or 3 built-in demo cases |

---

## INPUT DATA - What You Need & In What Form

### 1. Structured Financial Data (dicts OR file paths)

You can pass **Python dicts** directly OR **file paths** to `.json` / `.csv` / `.xlsx` files.

#### GST Data
```python
# As dict:
gst_data = {"gstr_3b_turnover": 5000000, "gstr_2a_turnover": 4900000}
# Or as file path:
gst_data = r"C:/docs/gst_data.json"     # or .csv / .xlsx
```

#### ITR Data
```python
itr_data = {"declared_income": 4800000, "tax_paid": 600000}
# Or: itr_data = r"C:/docs/itr_returns.xlsx"
```

#### Bank Statements
```python
bank_data = {
    "monthly_credits": [400000, 420000, 380000, 450000, 440000, 410000,
                        430000, 420000, 410000, 440000, 450000, 420000],  # 12 months
    "cheque_bounces": 0
}
# Or: bank_data = r"C:/docs/bank_statement.csv"
```

### 2. Unstructured Documents (PDF files)

Pass a list of absolute file paths to any PDFs:
```python
document_paths = [
    r"C:/docs/annual_report_2024.pdf",
    r"C:/docs/financial_statements.pdf",
    r"C:/docs/board_minutes.pdf",
    r"C:/docs/crisil_rating_report.pdf",
]
```

The system will:
- Extract text via **pdfplumber** (digital PDFs)
- Fall back to **pytesseract OCR** (scanned/image PDFs)
- Regex-extract financial figures (turnover, debt, profit, liabilities)
- Scan for risk keywords (fraud, insolvency, winding up, etc.)

### 3. Officer Notes (Site Visit / Due Diligence)
```python
officer_notes = {
    "factory_utilization":     85,     # 0-100 %
    "management_transparency": 0.9,    # 0.0-1.0
    "collateral_quality":      0.85,   # 0.0-1.0
    "observations": "Factory running at full capacity. Books shared promptly.",
}
```

### 4. Company Name (string)
```python
company_name = "TechCorp Industries Pvt Ltd"
```
The Research Agent will automatically crawl the web for this company.

---

## OUTPUT - What You Get

### Console Output
- Financial summary (GST turnover, mismatch %, income, credits, bounces)
- Live web research results (news, legal cases, MCA signals)
- LLM research analysis (risk assessment narrative from Ollama)
- Credit score breakdown (5 weighted components)
- Final decision: Approve / Approve with conditions / Reduce limit / Reject
- Recommended limit and interest rate
- LLM recommendation narrative (plain-English explanation)
- Score explanation (rule-based, auditable)

### Word Document (CAM)
A professional Credit Appraisal Memo (`CAM_CompanyName.docx`) containing:
1. Company Information & Date
2. Five Cs of Credit Analysis (Character, Capacity, Capital, Collateral, Conditions)
3. Credit Score & Decision
4. Decision Rationale
5. Key Risk Flags
6. AI-Generated Analyst Narrative (from LLM)
7. AI-Generated Research Analysis (from LLM)

---

## API Keys - Where to Get Them

| Service | Required? | How to Get | Notes |
|---------|-----------|------------|-------|
| **Ollama** | Recommended | [ollama.com](https://ollama.com) | Local, free, no API key. Run `ollama serve` then `ollama pull llama3` |
| DuckDuckGo Search | Built-in | No key needed | Free web search via `duckduckgo-search` library |
| Google News RSS | Built-in | No key needed | Fetches RSS feed from news.google.com |
| Indiankanoon | Built-in | No key needed | Scrapes public legal database |
| Tesseract OCR | Optional | [Download](https://github.com/UB-Mannheim/tesseract/wiki) | Only for scanned PDF documents |
| NEWS_API_KEY | Future | [newsapi.org](https://newsapi.org) | Free tier: 100 req/day |
| MCA_API_KEY | Future | Govt MCA21 portal | Requires government credentials |

### Quick Start: Ollama Setup
```bash
# 1. Download and install Ollama from https://ollama.com
# 2. Start the server:
ollama serve

# 3. Pull a model (in a new terminal):
ollama pull llama3          # recommended (8B params, ~4GB)
# OR smaller: ollama pull llama3.2:3b

# 4. Verify:
curl http://localhost:11434/api/tags
```

### Switching to HuggingFace Later
Only `llm_helper.py` needs to change. Replace the `ask_llm()` function body with HuggingFace Inference API calls. Everything else stays untouched.

---

## Installation & Setup

```bash
# 1. Navigate to project
cd credit_apprasial

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy env config
copy .env.example .env

# 5. (Optional) Start Ollama for LLM features
ollama serve
ollama pull llama3

# 6. Run
python main.py
```

---

## Scoring Model

### Weighted Components
| Component | Weight | What It Measures |
|-----------|--------|-----------------|
| Financial Strength | 30% | GST turnover, ITR validation, debt levels |
| Cashflow Stability | 25% | Bank credits, circular trading, cheque bounces |
| Litigation Risk | 20% | Court cases, director flags, asset charges |
| Sector Outlook | 15% | News sentiment, regulatory signals |
| Qualitative Adjustment | 10% | Site visit, management transparency, collateral |

### Decision Thresholds
| Score Range | Decision | Limit |
|-------------|----------|-------|
| > 0.75 | Approve | 100% of base limit |
| 0.60 - 0.75 | Approve with conditions | 75% of base limit |
| 0.45 - 0.60 | Reduce limit | 50% of base limit |
| < 0.45 | Reject | 0 |

### Pricing
```
Base Limit    = Avg Monthly Credits x 6
Interest Rate = 9.0% + (1 - Score) x 5%
```

---

## LLM Integration Points

The LLM (Ollama) is used in 3 places:
1. **Research Agent** - Analyses all collected web research and produces a risk-assessment narrative
2. **Recommendation Engine** - Generates a professional analyst narrative for the CAM document
3. **Logic Explainer** - Produces a non-technical explanation of the credit decision

**If Ollama is not running**, the system gracefully falls back to the rule-based engine. No errors, just `[LLM unavailable]` messages. Core scoring is always deterministic.

---

## Programmatic Usage

```python
from data_ingestor import DataIngestor
from research_agent import ResearchAgent
from recommendation_engine import RecommendationEngine
from logic_explainer import explain_score, explain_with_llm

# 1. Ingest data
ingestor = DataIngestor()
ingested = ingestor.run(gst_data, itr_data, bank_data, document_paths)

# 2. Research
agent = ResearchAgent()
research = agent.run(company_name, officer_notes)

# 3. Recommend
engine = RecommendationEngine()
result = engine.run(ingested, research, company_name)

print(result["final_credit_score"])    # 0.875
print(result["decision"])               # "Approve"
print(result["recommended_limit"])      # 2535000.00
print(result["interest_rate"])          # 9.62
print(result["cam_generated"])          # "CAM_TechCorp_Industries_Pvt_Ltd.docx"
print(result["llm_recommendation"])     # AI-generated narrative

# 4. Explain
print(explain_score(result))            # Rule-based breakdown
print(explain_with_llm(result))         # AI explanation
```

---

**Version**: 2.0 (Rule Engine + LLM Intelligence Layer)
**Status**: Fully functional - works with or without Ollama
