"""Schedule B (Form 1040) calculator.

Computation order (topological sort of derived_objects + result_fields depends_on):
  interest_entry_gross_amounts -> interest_entry_listed_amounts -> tips_deflation_excess_total
  -> interest_entry_abp_adjustments -> bond_premium_excess_total -> interest_entry_oid_adjustments
  -> seller_financed_interest_total -> other_interest_without_form_total -> k1_interest_total -> line_1_subtotal
  -> interest_nominee_total -> accrued_interest_total -> oid_adjustment_total -> abp_adjustment_total
  -> k1_dividend_listed_amounts -> k1_dividend_total -> dividend_subtotal -> dividend_nominee_total
  -> line_1_interest_payer_rows -> line_2_interest_total -> line_3_excludable_savings_bond_interest
  -> line_4_taxable_interest -> line_5_dividend_payer_rows -> line_6_ordinary_dividends
  -> line_7a_q1_foreign_account -> line_7a_q2_fbar_required -> line_7b_fbar_countries -> line_8_foreign_trust
  -> part_iii_required -> schedule_b_required
"""
from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from pipeline_automation_test.models.schedule_b import (
    DividendPayerRow,
    InterestIncomeEntry,
    InterestPayerRow,
    ScheduleBDerived,
    ScheduleBInputs,
    ScheduleBResult,
    load_schema,
)

SCHEDULE = "schedule_b"
ZERO = Decimal("0")
FORM_INT = "1099-INT"
FORM_OID = "1099-OID"

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAX_RULES_DIR = os.path.join(_BASE_DIR, "tax_rules")

# external dependency used by line_3_excludable_savings_bond_interest
EXT_FORM_8815_LINE_14 = "form_8815.line_14"
EXT_FORM_8815_RESULT_ID = "line_3_excludable_savings_bond_interest"


def _placeholder(result_id: str) -> Decimal:
    for rf in load_schema()["result_fields"]:
        if rf["id"] == result_id:
            return Decimal(str(rf["placeholder_default"]))
    raise KeyError(result_id)


def load_constants(tax_year: int) -> Dict[str, Any]:
    path = os.path.join(TAX_RULES_DIR, str(tax_year), f"{SCHEDULE}.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data["constants"]


def _z(v: Optional[Decimal]) -> Decimal:
    return v if v is not None else ZERO


# ---------------------------------------------------------------- derived ----

def _gross_amount(e: InterestIncomeEntry) -> Decimal:
    if e.form_type == FORM_INT:
        return _z(e.int_box1_interest_income) + _z(e.int_box3_savings_bond_treasury_interest) + _z(e.int_box10_market_discount)
    if e.form_type == FORM_OID:
        box2 = ZERO if e.oid_box2_is_tax_exempt is True else _z(e.oid_box2_other_periodic_interest)
        return _z(e.oid_box1_original_issue_discount) + _z(e.oid_box5_market_discount) + _z(e.oid_box8_treasury_oid) + box2
    return ZERO


def _abp_adjustment(e: InterestIncomeEntry) -> Decimal:
    if e.form_type == FORM_INT:
        return (min(_z(e.int_box11_bond_premium), _z(e.int_box1_interest_income))
                + min(_z(e.int_box12_treasury_bond_premium), _z(e.int_box3_savings_bond_treasury_interest))
                + _z(e.taxpayer_abp_adjustment))
    if e.form_type == FORM_OID:
        part = ZERO if e.oid_box2_is_tax_exempt is True else min(_z(e.oid_box10_bond_premium), _z(e.oid_box2_other_periodic_interest))
        return part + _z(e.taxpayer_abp_adjustment)
    return ZERO


def _bond_premium_excess(e: InterestIncomeEntry) -> Decimal:
    if e.form_type == FORM_INT:
        return (max(ZERO, _z(e.int_box11_bond_premium) - _z(e.int_box1_interest_income))
                + max(ZERO, _z(e.int_box12_treasury_bond_premium) - _z(e.int_box3_savings_bond_treasury_interest)))
    if e.form_type == FORM_OID and e.oid_box2_is_tax_exempt is not True:
        return max(ZERO, _z(e.oid_box10_bond_premium) - _z(e.oid_box2_other_periodic_interest))
    return ZERO


def _oid_adjustment(e: InterestIncomeEntry) -> Decimal:
    if e.form_type == FORM_OID:
        return _z(e.oid_box6_acquisition_premium) + _z(e.taxpayer_oid_adjustment)
    return ZERO


# ------------------------------------------------------------------ main -----

def calculate_schedule_b(
    inputs: ScheduleBInputs,
    external_values: Dict[str, Optional[Decimal]],
) -> Tuple[ScheduleBDerived, ScheduleBResult, List[Dict[str, Any]]]:
    constants = load_constants(inputs.tax_year)
    threshold = Decimal(str(constants["SCHEDULE_B_INCOME_THRESHOLD"]))

    ie = inputs.interest_income_entries
    iwf = inputs.interest_without_form_entries
    de = inputs.ordinary_dividend_entries
    k1 = inputs.schedule_k1_entries

    gross = [_gross_amount(e) for e in ie]
    listed = [max(ZERO, g) for g in gross]
    tips_excess = sum((max(ZERO, -g) for g in gross), ZERO)
    abp_adj = [_abp_adjustment(e) for e in ie]
    bp_excess = sum((_bond_premium_excess(e) for e in ie), ZERO)
    oid_adj = [_oid_adjustment(e) for e in ie]
    seller_total = sum((e.amount for e in iwf if e.is_seller_financed_residence is True), ZERO)
    other_total = sum((e.amount for e in iwf if e.is_seller_financed_residence is not True), ZERO)
    k1_interest_total = sum((_z(e.interest_income) for e in k1), ZERO)
    line_1_subtotal = seller_total + sum(listed, ZERO) + k1_interest_total + other_total
    nominee_total = sum((_z(e.nominee_amount) for e in ie), ZERO)
    accrued_total = sum((_z(e.accrued_interest_paid) for e in ie), ZERO)
    oid_total = sum(oid_adj, ZERO)
    abp_total = sum(abp_adj, ZERO)
    k1_div_listed = [_z(e.ordinary_dividends) - _z(e.ptep_dividend_amount) for e in k1]
    k1_div_total = sum(k1_div_listed, ZERO)
    div_subtotal = sum((_z(e.box1a_ordinary_dividends) for e in de), ZERO) + k1_div_total
    div_nominee_total = sum((_z(e.nominee_amount) for e in de), ZERO)

    # line_1_interest_payer_rows
    rows: List[InterestPayerRow] = []
    for e in iwf:
        if e.is_seller_financed_residence is True:
            rows.append(InterestPayerRow("seller_financed_mortgage", e.payer_name, e.amount, e.buyer_ssn, e.buyer_address))
    for e, amt in zip(ie, listed):
        rows.append(InterestPayerRow("payer", e.payer_name, amt))
    for e in k1:
        if _z(e.interest_income) > 0:
            rows.append(InterestPayerRow("payer", e.entity_name, e.interest_income))
    for e in iwf:
        if e.is_seller_financed_residence is not True:
            rows.append(InterestPayerRow("payer", e.payer_name, e.amount))
    adjustments = [
        ("Nominee Distribution", nominee_total),
        ("Accrued Interest", accrued_total),
        ("OID Adjustment", oid_total),
        ("ABP Adjustment", abp_total),
    ]
    if any(v > 0 for _, v in adjustments):
        rows.append(InterestPayerRow("subtotal", "Subtotal", line_1_subtotal))
        for label, v in adjustments:
            if v > 0:
                rows.append(InterestPayerRow("adjustment", label, -v))

    line_2 = line_1_subtotal - nominee_total - accrued_total - oid_total - abp_total

    # line_3 (external dependency)
    pending: List[Dict[str, Any]] = []
    ext = external_values.get(EXT_FORM_8815_LINE_14)
    if ext is None:
        line_3 = _placeholder(EXT_FORM_8815_RESULT_ID)
        pending.append({"id": EXT_FORM_8815_RESULT_ID, "depends_on_module": "form_8815", "using_placeholder": True})
    else:
        line_3 = ext
        pending.append({"id": EXT_FORM_8815_RESULT_ID, "depends_on_module": "form_8815", "using_placeholder": False})

    line_4 = line_2 - line_3

    div_rows: List[DividendPayerRow] = [DividendPayerRow("payer", e.payer_name, _z(e.box1a_ordinary_dividends)) for e in de]
    for e, amt in zip(k1, k1_div_listed):
        if amt > 0:
            div_rows.append(DividendPayerRow("payer", e.entity_name, amt))
    if div_nominee_total > 0:
        div_rows.append(DividendPayerRow("subtotal", "Subtotal", div_subtotal))
        div_rows.append(DividendPayerRow("adjustment", "Nominee Distribution", -div_nominee_total))
    line_6 = div_subtotal - div_nominee_total

    q1 = "Yes" if inputs.has_foreign_financial_account is True else "No"
    if q1 == "Yes":
        q2: Optional[str] = "Yes" if inputs.fbar_filing_required is True else "No"
    else:
        q2 = None
    countries: List[str] = []
    if q2 == "Yes":
        for c in inputs.fbar_foreign_countries:
            c = c.strip()
            if c not in countries:
                countries.append(c)
    line_8 = "Yes" if inputs.foreign_trust_distribution_or_grantor_or_transferor is True else "No"

    part_iii = (
        line_4 > threshold
        or line_6 > threshold
        or inputs.has_foreign_financial_account is True
        or inputs.foreign_trust_distribution_or_grantor_or_transferor is True
    )
    sched_b_required = (
        part_iii
        or seller_total > 0
        or accrued_total > 0
        or oid_total > 0
        or abp_total > 0
        or line_3 > 0
        or nominee_total > 0
        or div_nominee_total > 0
    )

    derived = ScheduleBDerived(
        interest_entry_gross_amounts=gross,
        interest_entry_listed_amounts=listed,
        tips_deflation_excess_total=tips_excess,
        interest_entry_abp_adjustments=abp_adj,
        bond_premium_excess_total=bp_excess,
        interest_entry_oid_adjustments=oid_adj,
        seller_financed_interest_total=seller_total,
        other_interest_without_form_total=other_total,
        k1_interest_total=k1_interest_total,
        line_1_subtotal=line_1_subtotal,
        interest_nominee_total=nominee_total,
        accrued_interest_total=accrued_total,
        oid_adjustment_total=oid_total,
        abp_adjustment_total=abp_total,
        k1_dividend_listed_amounts=k1_div_listed,
        k1_dividend_total=k1_div_total,
        dividend_subtotal=div_subtotal,
        dividend_nominee_total=div_nominee_total,
        part_iii_required=bool(part_iii),
        schedule_b_required=bool(sched_b_required),
    )
    result = ScheduleBResult(
        line_1_interest_payer_rows=rows,
        line_2_interest_total=line_2,
        line_3_excludable_savings_bond_interest=line_3,
        line_4_taxable_interest=line_4,
        line_5_dividend_payer_rows=div_rows,
        line_6_ordinary_dividends=line_6,
        line_7a_q1_foreign_account=q1,
        line_7a_q2_fbar_required=q2,
        line_7b_fbar_countries=countries,
        line_8_foreign_trust=line_8,
    )
    return derived, result, pending
