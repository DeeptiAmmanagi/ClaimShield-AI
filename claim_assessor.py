"""Deterministic, transparent demo claim rules. Not an insurer decision."""
from pathlib import Path
from datetime import date

from .policy_reader import load_policy
try:
    from .claim_extractor import extract_claim_details
    from .coverage_checker import check_waiting_period
except ImportError:
    from claim_extractor import extract_claim_details
    from coverage_checker import check_waiting_period


def assess_claim(pdf_path, policy_start_date, condition_type, policy_sum_insured=None,
                 policy_terms=None, policy_end_date=None, prior_claims_total=0):
    policy = dict(policy_terms or load_policy())
    claim = extract_claim_details(pdf_path)
    result = {
        "patient_name": claim.get("patient_name", "Not extracted"),
        "hospital_name": claim.get("hospital_name", "Not extracted"),
        "treatment": claim.get("treatment", "Not extracted"),
        "bill_amount": float(claim.get("bill_amount") or 0),
        "admission_date": claim.get("admission_date"),
        "discharge_date": claim.get("discharge_date"),
        "status": "MANUAL_REVIEW", "reason": "", "eligible_amount": 0.0,
        "copay_percentage": 0.0, "copay_amount": 0.0, "estimated_payable": 0.0,
        "policy_basis": "Issued policy snapshot" if policy_terms else "Sample policy fallback",
        "is_simulated": True,
    }
    if claim.get("extraction_status") != "complete" or result["bill_amount"] <= 0:
        result["reason"] = "Bill extraction incomplete or bill amount invalid; manual review required."
        return result
    try:
        admission = date.fromisoformat(result["admission_date"])
        discharge = date.fromisoformat(result["discharge_date"])
        start = date.fromisoformat(policy_start_date)
        if discharge < admission:
            raise ValueError("Discharge date precedes admission date.")
        if admission < start:
            result.update(status="REJECTED", reason="Admission date is before policy commencement.")
            return result
        if policy_end_date and admission > date.fromisoformat(policy_end_date):
            result.update(status="REJECTED", reason="Admission date is after policy expiry.")
            return result
    except (TypeError, ValueError) as exc:
        result["reason"] = f"Invalid or missing policy/claim date: {exc}. Manual review required."
        return result
    waiting = check_waiting_period(policy, policy_start_date, result["admission_date"], condition_type)
    result["waiting_period"] = waiting.get("message", "")
    if not waiting.get("eligible"):
        result.update(status="REJECTED", reason=waiting.get("message", "Waiting period not met."))
        return result
    total_sum = float(policy_sum_insured if policy_sum_insured is not None else policy.get("sum_insured", 0))
    remaining = max(0.0, total_sum - float(prior_claims_total or 0))
    eligible = min(result["bill_amount"], remaining)
    limits = policy.get("financial_limits", {})
    copay_pct = float(limits.get("co_payment_percentage", 0) or 0)
    copay = eligible * copay_pct / 100.0
    deductible = float(limits.get("deductible", 0) or 0)
    payable = max(0.0, eligible - copay - deductible)
    status = "APPROVED" if abs(payable - result["bill_amount"]) < 0.01 else "PARTIAL"
    result.update(status=status, reason="Passed configured date and waiting-period checks. Policy sub-limits, exclusions, room-rent proportionate deductions and medical necessity still require reviewer verification.", eligible_amount=round(eligible, 2), copay_percentage=copay_pct, copay_amount=round(copay, 2), deductible=deductible, estimated_payable=round(payable, 2), remaining_sum_insured=round(remaining, 2), prior_claims_total=float(prior_claims_total or 0))
    return result
