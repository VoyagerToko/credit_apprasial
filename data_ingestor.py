# data_ingestor.py

from typing import Dict, List, Optional
import os
import re
import json

import pdfplumber
import pandas as pd

# OCR support (requires Tesseract installed on system)
try:
    import pytesseract
    from pdf2image import convert_from_path
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False


class DataIngestor:
    """
    Multi-format document ingestor for Credit Appraisal.

    Accepts:
      Structured  : GST dict / CSV / Excel
      Unstructured: PDF (text-based or scanned via OCR)
      Bank data   : monthly credits list or CSV

    Tesseract OCR note:
      Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki
      Then pass tesseract_cmd path to __init__ OR set TESSDATA_PREFIX env var.
    """

    def __init__(self, tesseract_cmd: Optional[str] = None):
        if tesseract_cmd and OCR_AVAILABLE:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    # ----------------------------
    # PDF Extraction Utilities
    # ----------------------------
    def _extract_text_from_pdf(self, pdf_path: str) -> tuple:
        """Returns (text, confidence_score). Tries pdfplumber first, OCR as fallback."""
        if not os.path.exists(pdf_path):
            return "", 0.0

        text = ""
        confidence = 0.0

        # Step 1: Try native text extraction (fast, accurate for digital PDFs)
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"

            if len(text.strip()) > 100:
                confidence = 0.95
                return text, confidence
        except Exception:
            pass

        # Step 2: OCR fallback for scanned / image-based PDFs
        if OCR_AVAILABLE:
            try:
                images = convert_from_path(pdf_path, dpi=200)
                for img in images:
                    text += pytesseract.image_to_string(img, lang="eng") + "\n"
                confidence = 0.72
            except Exception as e:
                text = ""
                confidence = 0.0
        else:
            text = text  # keep whatever pdfplumber managed
            confidence = 0.50 if text.strip() else 0.0

        return text, confidence

    def _extract_financials_from_text(self, text: str) -> Dict:
        """Use regex to pull key figures out of any annual-report style PDF text."""
        result = {}
        text_lower = text.lower()

        def _parse_num(s: str) -> float:
            try:
                return float(s.replace(",", ""))
            except ValueError:
                return 0.0

        def _unit_mult(ctx: str) -> float:
            ctx = ctx.lower()
            if "crore" in ctx or "cr." in ctx:
                return 1e7
            if "lakh" in ctx or "lac" in ctx:
                return 1e5
            return 1.0

        patterns = {
            "turnover": [
                r"(?:net\s+)?(?:turnover|revenue|sales)[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
                r"total\s+income[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
            ],
            "total_debt": [
                r"(?:total\s+)?borrowings?[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
                r"(?:secured|unsecured)\s+loans?[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
            ],
            "net_profit": [
                r"profit\s+(?:after\s+tax|for\s+the\s+year)[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
                r"net\s+profit[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
            ],
            "contingent_liabilities": [
                r"contingent\s+liabilit(?:y|ies)[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
            ],
            "related_party_exposure": [
                r"related\s+party\s+transactions?[:\s]+(?:rs\.?\s*)?([\d,\.]+)",
            ],
        }

        for field, pats in patterns.items():
            for pat in pats:
                m = re.search(pat, text_lower)
                if m:
                    val = _parse_num(m.group(1))
                    ctx = text_lower[max(0, m.start() - 5): m.end() + 25]
                    val *= _unit_mult(ctx)
                    result[field] = val
                    break

        return result

    def _load_structured_file(self, path: str) -> Dict:
        """Load GST / ITR / bank data from JSON, CSV, or Excel file."""
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".json":
                with open(path) as f:
                    return json.load(f)
            elif ext == ".csv":
                df = pd.read_csv(path)
                return df.to_dict(orient="list")
            elif ext in (".xlsx", ".xls"):
                df = pd.read_excel(path)
                return df.to_dict(orient="list")
        except Exception as e:
            print(f"  ⚠️  Could not load file {path}: {e}")
        return {}

    # ----------------------------
    # Structured Data Processing
    # ----------------------------
    def process_gst_data(self, gst_data: Dict) -> Dict:
        """
        Expects GST structured data (GSTR-1, 2A, 3B)
        Returns reconciliation insights.
        """
        gst_turnover = gst_data.get("gstr_3b_turnover", 0)
        gstr_2a_turnover = gst_data.get("gstr_2a_turnover", 0)
        
        # Calculate mismatch percentage
        mismatch = 0
        if gstr_2a_turnover > 0:
            mismatch = abs(gstr_2a_turnover - gst_turnover) / gstr_2a_turnover * 100
        
        flags = []
        if mismatch > 20:
            flags.append(f"HIGH_MISMATCH: GSTR-2A vs 3B mismatch of {mismatch:.2f}%")
        if gst_turnover == 0:
            flags.append("NO_GST_TURNOVER: Company reported zero GST turnover")
        
        return {
            "gst_turnover": gst_turnover,
            "gstr_2a_turnover": gstr_2a_turnover,
            "gstr_2a_vs_3b_mismatch": round(mismatch, 2),
            "gst_flags": flags
        }

    def process_itr_data(self, itr_data: Dict) -> Dict:
        """
        Extracts declared income, tax paid, and anomalies.
        """
        declared_income = itr_data.get("declared_income", 0)
        tax_paid = itr_data.get("tax_paid", 0)
        
        flags = []
        # Check if tax paid is suspiciously low
        if declared_income > 0:
            tax_rate = tax_paid / declared_income
            if tax_rate < 0.05:  # Less than 5% effective tax rate
                flags.append(f"LOW_TAX_RATE: Only {tax_rate*100:.2f}% tax paid on declared income")
        
        if declared_income == 0:
            flags.append("ZERO_INCOME_DECLARED: No income declared in ITR")
        
        return {
            "declared_income": declared_income,
            "tax_paid": tax_paid,
            "itr_flags": flags
        }

    def process_bank_statements(self, bank_data: Dict) -> Dict:
        """
        Detects circular trading, revenue spikes, cheque bounces.
        """
        monthly_credits = bank_data.get("monthly_credits", [])
        cheque_bounces = bank_data.get("cheque_bounces", 0)
        
        # Calculate average monthly credits
        avg_monthly_credits = sum(monthly_credits) / len(monthly_credits) if monthly_credits else 0
        
        # Detect circular trading pattern (high variance + repetitive transactions)
        circular_trading = False
        variance = 0
        if len(monthly_credits) > 1:
            mean = sum(monthly_credits) / len(monthly_credits)
            variance = sum((x - mean) ** 2 for x in monthly_credits) / len(monthly_credits)
            # High variance with low average could indicate circular trading
            if variance > (mean ** 2) and cheque_bounces > 5:
                circular_trading = True
        
        flags = []
        if circular_trading:
            flags.append("CIRCULAR_TRADING_DETECTED: High variance in credits with bounced cheques")
        if cheque_bounces > 10:
            flags.append(f"HIGH_CHEQUE_BOUNCES: {cheque_bounces} bounced cheques detected")
        if avg_monthly_credits == 0:
            flags.append("NO_BANK_CREDITS: No credits detected in bank statements")
        
        return {
            "avg_monthly_credits": round(avg_monthly_credits, 2),
            "monthly_variance": round(variance, 2),
            "cheque_bounces": cheque_bounces,
            "circular_trading_detected": circular_trading,
            "bank_flags": flags
        }

    # ----------------------------
    # Unstructured Data Processing
    # ----------------------------
    def parse_unstructured_documents(self, document_paths: List[str]) -> Dict:
        """
        Parses actual PDF files:
          - Annual reports, financial statements, board minutes,
            rating agency reports, shareholding patterns, sanction letters.
        Uses pdfplumber for digital PDFs; falls back to pytesseract OCR
        for scanned / image-based PDFs.

        Pass a list of file paths, e.g.:
          [
            r"C:/docs/annual_report_2024.pdf",
            r"C:/docs/bank_sanction_letter.pdf",
            r"C:/docs/rating_report_crisil.pdf",
          ]
        """
        aggregated_metrics = {}
        all_flags = []
        confidence_scores = []
        parsed_texts = {}

        if not document_paths:
            all_flags.append("NO_DOCUMENTS: No supporting documents provided")
        
        for path in document_paths:
            if not os.path.exists(path):
                all_flags.append(f"FILE_NOT_FOUND: {path}")
                continue

            doc_name = os.path.basename(path)
            print(f"  📄 Parsing: {doc_name}", end=" ... ", flush=True)
            text, confidence = self._extract_text_from_pdf(path)
            confidence_scores.append(confidence)

            method = "pdfplumber" if confidence >= 0.9 else ("OCR" if confidence >= 0.5 else "failed")
            print(f"[{method}, confidence={confidence:.0%}]")

            parsed_texts[doc_name] = text[:500]  # store preview

            # Extract financial metrics
            metrics = self._extract_financials_from_text(text)
            for k, v in metrics.items():
                if k not in aggregated_metrics or v > 0:
                    aggregated_metrics[k] = v

            # Flag if document seems unreadable
            if confidence < 0.5:
                all_flags.append(f"LOW_CONFIDENCE_OCR: {doc_name} may be unreadable (conf={confidence:.0%})")

            # Scan for risk keywords
            risk_keywords = {
                "winding up": "WINDING_UP_NOTICE",
                "insolvency": "INSOLVENCY_PROCEEDING",
                "non-performing": "NPA_REFERENCE",
                "fraud": "FRAUD_MENTIONED",
                "default": "DEFAULT_MENTIONED",
                "wilful defaulter": "WILFUL_DEFAULTER",
                "moratorium": "MORATORIUM_MENTIONED",
                "legal notice": "LEGAL_NOTICE_IN_DOC",
                "cheque dishonour": "CHEQUE_DISHONOUR",
            }
            for kw, flag_code in risk_keywords.items():
                if kw in text.lower():
                    all_flags.append(f"{flag_code}: keyword '{kw}' found in {doc_name}")

        avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0

        return {
            "debt_obligations": aggregated_metrics.get("total_debt", 0),
            "contingent_liabilities": aggregated_metrics.get("contingent_liabilities", 0),
            "related_party_exposure": aggregated_metrics.get("related_party_exposure", 0),
            "doc_extracted_turnover": aggregated_metrics.get("turnover", 0),
            "doc_extracted_net_profit": aggregated_metrics.get("net_profit", 0),
            "document_flags": all_flags,
            "ocr_confidence_score": round(avg_confidence, 2),
            "documents_processed": len(document_paths),
            "document_previews": parsed_texts,
        }

    # ----------------------------
    # Main Runner
    # ----------------------------
    def run(
        self,
        gst_data,         # Dict OR path to .json/.csv/.xlsx
        itr_data,         # Dict OR path to .json/.csv/.xlsx
        bank_data,        # Dict OR path to .json/.csv/.xlsx
        document_paths: List[str] = None,   # List of PDF file paths
    ) -> Dict:
        """
        Master ingestor. All inputs can be either raw dicts or file paths.

        document_paths examples:
          Annual report  : r"C:/docs/annual_report_2024.pdf"
          Financial stmt : r"C:/docs/financials.pdf"
          Board minutes  : r"C:/docs/board_minutes.pdf"
          Rating report  : r"C:/docs/crisil_report.pdf"
          Shareholding   : r"C:/docs/shareholding_pattern.pdf"
          Sanction letter: r"C:/docs/bank_sanction_hdfc.pdf"
        """
        if document_paths is None:
            document_paths = []

        # Accept file paths in place of dicts for structured data
        if isinstance(gst_data, str):
            gst_data = self._load_structured_file(gst_data)
        if isinstance(itr_data, str):
            itr_data = self._load_structured_file(itr_data)
        if isinstance(bank_data, str):
            bank_data = self._load_structured_file(bank_data)

        gst = self.process_gst_data(gst_data)
        itr = self.process_itr_data(itr_data)
        bank = self.process_bank_statements(bank_data)

        if document_paths:
            print("\n📂 Parsing unstructured documents...")
        docs = self.parse_unstructured_documents(document_paths)

        return {
            "financial_data": {
                **gst,
                **itr,
                **bank,
                **docs,
            }
        }