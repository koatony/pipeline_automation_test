"""Schedule B (Form 1040) validators.

Two kinds of checks only:
  * built-in: MISSING_REQUIRED_INPUT, UNSUPPORTED_TAX_YEAR, INVALID_TYPE (all blocking),
    plus ASSUMED_DEFAULT warnings driven by each input's schema ``when_missing`` (C-8);
  * every entry of the draft's ``validations`` block (code = id, severity from the draft).

Value recognition (empty / valid / type mismatch) follows prompts/input_conventions.md.
"""
from __future__ import annotations

import math
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from pipeline_automation_test.models.schedule_b import (
    ScheduleBDerived,
    ScheduleBInputs,
    ScheduleBResult,
    ValidationIssue,
    load_schema,
)

BLOCKING = "blocking"
WARNING = "warning"
ZERO = Decimal("0")
FORM_INT = "1099-INT"
FORM_OID = "1099-OID"
K1_FORMS = ("1065", "1120-S", "1041")

_EMPTY = object()     # marker: C-1 empty value
_INVALID = object()   # marker: C-3 type mismatch

# C-2 number string format (ASCII digits only)
_NUMBER_RE = re.compile(r"^-?\$?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?$")


# ------------------------------------------------------------ type system ---

def _parse_type(t: str) -> Dict[str, Any]:
    t = t.strip()
    nullable = False
    if t.endswith("|null"):
        nullable = True
        t = t[: -len("|null")].strip()
    if t.startswith("array<") and t.endswith(">"):
        return {"kind": "array", "item": _parse_type(t[len("array<"):-1]), "nullable": nullable}
    if t.startswith("object{") and t.endswith("}"):
        attrs: Dict[str, Dict[str, Any]] = {}
        body = t[len("object{"):-1]
        for part in body.split(","):
            if not part.strip():
                continue
            name, typ = part.split(":", 1)
            attrs[name.strip()] = _parse_type(typ)
        return {"kind": "object", "attrs": attrs, "nullable": nullable}
    return {"kind": t, "nullable": nullable}


def is_empty(v: Any) -> bool:
    """C-1."""
    return v is None or (isinstance(v, str) and v.strip() == "")


def parse_number(v: Any) -> Any:
    """C-2 number. Returns Decimal or _INVALID (caller handles emptiness)."""
    if isinstance(v, bool):
        return _INVALID
    if isinstance(v, Decimal):
        return v if v.is_finite() else _INVALID
    if isinstance(v, int):
        return Decimal(v)
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return _INVALID
        return Decimal(str(v))
    if isinstance(v, str):
        s = v.strip()
        if not _NUMBER_RE.match(s):
            return _INVALID
        try:
            return Decimal(s.replace("$", "").replace(",", ""))
        except InvalidOperation:
            return _INVALID
    return _INVALID


def _parse_scalar(kind: str, v: Any) -> Any:
    if kind == "number":
        return parse_number(v)
    if kind == "integer":
        d = parse_number(v)
        if d is _INVALID or d != d.to_integral_value():
            return _INVALID
        return int(d)
    if kind == "boolean":
        return v if isinstance(v, bool) else _INVALID
    if kind == "string":
        return v.strip() if isinstance(v, str) else _INVALID
    return _INVALID


# ------------------------------------------------------------ normalization ---

def _normalize_list(input_id: str, spec: Dict[str, Any], raw: Any, issues: List[ValidationIssue]) -> Any:
    """Returns normalized list or _INVALID. Element / attribute problems are appended to issues."""
    if not isinstance(raw, list):
        return _INVALID
    item = spec["item"]
    out: List[Any] = []
    ok = True
    for i, el in enumerate(raw):
        path = f"{input_id}[{i}]"
        if item["kind"] == "object":
            # C-5: null element or non-object element -> INVALID_TYPE
            if not isinstance(el, dict):
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, path, f"{path} must be an object."))
                ok = False
                continue
            obj: Dict[str, Any] = {}
            for attr, aspec in item["attrs"].items():
                apath = f"{path}.{attr}"
                av = el.get(attr)
                if is_empty(av):
                    if aspec["nullable"]:
                        obj[attr] = None
                    else:
                        issues.append(ValidationIssue("MISSING_REQUIRED_INPUT", BLOCKING, apath, f"{apath} is required."))
                        ok = False
                    continue
                pv = _parse_scalar(aspec["kind"], av)
                if pv is _INVALID:
                    issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, apath, f"{apath} must be {aspec['kind']}."))
                    ok = False
                    continue
                obj[attr] = pv
            out.append(obj)
        else:
            if is_empty(el):
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, path, f"{path} must be a non-empty {item['kind']}."))
                ok = False
                continue
            pv = _parse_scalar(item["kind"], el)
            if pv is _INVALID:
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, path, f"{path} must be {item['kind']}."))
                ok = False
                continue
            out.append(pv)
    return out if ok else None


def normalize_inputs(raw_inputs: Dict[str, Any]) -> Tuple[Dict[str, Any], List[ValidationIssue]]:
    """Built-in checks + normalization. Empty optional inputs get when_missing.value (C-8 rule 1)."""
    schema = load_schema()
    issues: List[ValidationIssue] = []
    norm: Dict[str, Any] = {}
    raw_inputs = raw_inputs or {}
    for inp in schema["inputs"]:
        iid = inp["id"]
        spec = _parse_type(inp["type"])
        raw = raw_inputs.get(iid)
        if is_empty(raw):
            if inp.get("required"):
                issues.append(ValidationIssue("MISSING_REQUIRED_INPUT", BLOCKING, iid, f"{iid} is required."))
                norm[iid] = None
            else:
                norm[iid] = _copy_default(inp["when_missing"]["value"])
            continue
        if spec["kind"] == "array":
            v = _normalize_list(iid, spec, raw, issues)
            if v is _INVALID:
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, iid, f"{iid} must be an array."))
                v = None
        elif spec["kind"] == "object":
            v = _INVALID if not isinstance(raw, dict) else raw
            if v is _INVALID:
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, iid, f"{iid} must be an object."))
                v = None
        else:
            v = _parse_scalar(spec["kind"], raw)
            if v is _INVALID:
                issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, iid, f"{iid} must be {spec['kind']}."))
                v = None
        norm[iid] = v

    ty = norm.get("tax_year")
    if ty is not None and ty not in schema["supported_tax_years"]:
        issues.append(ValidationIssue("UNSUPPORTED_TAX_YEAR", BLOCKING, "tax_year", f"Tax year {ty} is not supported."))
    return norm, issues


def _copy_default(v: Any) -> Any:
    return list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v)


def _external_specs() -> Dict[str, Dict[str, Any]]:
    specs: Dict[str, Dict[str, Any]] = {}
    for rf in load_schema()["result_fields"]:
        for key, es in (rf.get("expected_schema") or {}).items():
            specs[key] = es
    return specs


def normalize_external(external_results: Optional[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[ValidationIssue]]:
    """C-3 / C-4 for external values: empty -> not provided (placeholder); mismatch -> INVALID_TYPE."""
    external_results = external_results or {}
    issues: List[ValidationIssue] = []
    out: Dict[str, Any] = {}
    for key, es in _external_specs().items():
        raw = external_results.get(key)
        if is_empty(raw):
            out[key] = None
            continue
        v = _parse_scalar(es["type"], raw)
        if v is _INVALID:
            issues.append(ValidationIssue("INVALID_TYPE", BLOCKING, key, f"{key} must be {es['type']}."))
            out[key] = None
            continue
        out[key] = v
    return out, issues


# ------------------------------------------------------- C-8 ASSUMED_DEFAULT ---

_COND_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*為\s*(true|false)\s*$")


def _json_equal(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b


def _condition_holds(cond: str, values: Dict[str, Any]) -> bool:
    m = _COND_RE.match(cond)
    if not m:
        # unknown condition syntax: be conservative and ask the taxpayer
        return True
    field, lit = m.group(1), m.group(2)
    return values.get(field) is (lit == "true")


def assumed_default_issues(raw_inputs: Dict[str, Any], norm: Dict[str, Any], phase: str) -> List[ValidationIssue]:
    """phase="always": confirm_when == "always" (emitted even when blocked).
    phase="conditional": field conditions, evaluated after calculation on the normalized values."""
    raw_inputs = raw_inputs or {}
    issues: List[ValidationIssue] = []
    for inp in load_schema()["inputs"]:
        wm = inp.get("when_missing")
        if inp.get("required") or not wm:
            continue
        cw = wm.get("confirm_when", "never")
        if cw == "never":
            continue
        if (cw == "always") != (phase == "always"):
            continue
        iid = inp["id"]
        raw = raw_inputs.get(iid)
        triggered = is_empty(raw) or _json_equal(raw, wm["value"])
        if not triggered:
            continue
        if cw != "always" and not _condition_holds(cw, norm):
            continue
        issues.append(ValidationIssue("ASSUMED_DEFAULT", WARNING, iid, wm.get("question") or ""))
    return issues


# ----------------------------------------------------- draft validations ----

def _z(v: Optional[Decimal]) -> Decimal:
    return v if v is not None else ZERO


_INT_NONNEG_ATTRS = [
    "int_box1_interest_income", "int_box3_savings_bond_treasury_interest", "int_box10_market_discount",
    "int_box11_bond_premium", "int_box12_treasury_bond_premium", "oid_box1_original_issue_discount",
    "oid_box2_other_periodic_interest", "oid_box5_market_discount", "oid_box6_acquisition_premium",
    "oid_box10_bond_premium", "nominee_amount", "accrued_interest_paid", "taxpayer_abp_adjustment",
    "taxpayer_oid_adjustment",
]
_OID_ONLY_AMOUNT_ATTRS = [
    "oid_box1_original_issue_discount", "oid_box2_other_periodic_interest", "oid_box5_market_discount",
    "oid_box6_acquisition_premium", "oid_box8_treasury_oid", "oid_box10_bond_premium", "taxpayer_oid_adjustment",
]
_INT_ONLY_AMOUNT_ATTRS = [
    "int_box1_interest_income", "int_box3_savings_bond_treasury_interest", "int_box10_market_discount",
    "int_box11_bond_premium", "int_box12_treasury_bond_premium",
]


def _nz(v: Optional[Decimal]) -> bool:
    return v is not None and v != 0


def validate_rules(
    inputs: ScheduleBInputs,
    derived: ScheduleBDerived,
    result: ScheduleBResult,
    external_values: Dict[str, Any],
) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []
    ie = inputs.interest_income_entries
    iwf = inputs.interest_without_form_entries
    de = inputs.ordinary_dividend_entries

    # NEGATIVE_AMOUNT
    for i, e in enumerate(ie):
        for attr in _INT_NONNEG_ATTRS:
            v = getattr(e, attr)
            if v is not None and v < 0:
                p = f"interest_income_entries[{i}].{attr}"
                issues.append(ValidationIssue("NEGATIVE_AMOUNT", BLOCKING, p, f"{p} cannot be negative."))
    for i, e in enumerate(iwf):
        if e.amount is not None and e.amount < 0:
            p = f"interest_without_form_entries[{i}].amount"
            issues.append(ValidationIssue("NEGATIVE_AMOUNT", BLOCKING, p, f"{p} cannot be negative."))
    for i, e in enumerate(de):
        for attr in ("box1a_ordinary_dividends", "nominee_amount"):
            v = getattr(e, attr)
            if v is not None and v < 0:
                p = f"ordinary_dividend_entries[{i}].{attr}"
                issues.append(ValidationIssue("NEGATIVE_AMOUNT", BLOCKING, p, f"{p} cannot be negative."))
    k1 = inputs.schedule_k1_entries
    for i, e in enumerate(k1):
        for attr in ("interest_income", "ordinary_dividends", "ptep_dividend_amount"):
            v = getattr(e, attr)
            if v is not None and v < 0:
                p = f"schedule_k1_entries[{i}].{attr}"
                issues.append(ValidationIssue("NEGATIVE_AMOUNT", BLOCKING, p, f"{p} cannot be negative."))

    for i, e in enumerate(k1):
        path = f"schedule_k1_entries[{i}]"
        form = e.k1_form.strip() if isinstance(e.k1_form, str) else e.k1_form
        # INVALID_K1_FORM_TYPE
        if form not in K1_FORMS:
            issues.append(ValidationIssue("INVALID_K1_FORM_TYPE", BLOCKING, f"{path}.k1_form",
                                          f"{path}.k1_form must be \"1065\", \"1120-S\" or \"1041\" (got {e.k1_form!r})."))
        ptep = e.ptep_dividend_amount
        pp = f"{path}.ptep_dividend_amount"
        # K1_PTEP_EXCEEDS_DIVIDENDS
        if ptep is not None and ptep > _z(e.ordinary_dividends):
            issues.append(ValidationIssue("K1_PTEP_EXCEEDS_DIVIDENDS", BLOCKING, pp,
                                          f"{pp} exceeds {path}.ordinary_dividends."))
        # K1_PTEP_DIVIDEND_EXCLUDED
        if ptep is not None and ptep > 0:
            issues.append(ValidationIssue("K1_PTEP_DIVIDEND_EXCLUDED", WARNING, pp,
                                          f"PTEP amount was excluded from the ordinary dividends of {path}; confirm it was determined from Schedule K-3 Part V or your own annual PTEP accounts."))
        # K1_PTEP_ON_ESTATE_TRUST_K1
        if form == "1041" and ptep is not None and ptep > 0:
            issues.append(ValidationIssue("K1_PTEP_ON_ESTATE_TRUST_K1", WARNING, pp,
                                          f"The Schedule K-1 (Form 1041) instructions do not provide a PTEP exclusion; please confirm {pp}."))

    for i, e in enumerate(ie):
        path = f"interest_income_entries[{i}]"
        # INVALID_INTEREST_FORM_TYPE
        if e.form_type not in (FORM_INT, FORM_OID):
            issues.append(ValidationIssue("INVALID_INTEREST_FORM_TYPE", BLOCKING, f"{path}.form_type",
                                          f"{path}.form_type must be \"1099-INT\" or \"1099-OID\" (got {e.form_type!r})."))
        # INTEREST_BOX_FORM_MISMATCH
        mismatch = False
        if e.form_type == FORM_INT:
            mismatch = any(_nz(getattr(e, a)) for a in _OID_ONLY_AMOUNT_ATTRS) or e.oid_box2_is_tax_exempt is True
        elif e.form_type == FORM_OID:
            mismatch = any(_nz(getattr(e, a)) for a in _INT_ONLY_AMOUNT_ATTRS)
        if mismatch:
            issues.append(ValidationIssue("INTEREST_BOX_FORM_MISMATCH", BLOCKING, path,
                                          f"{path} has box values that do not belong to {e.form_type}."))
        # ENTRY_REDUCTIONS_EXCEED_INTEREST
        reductions = (_z(e.nominee_amount) + _z(e.accrued_interest_paid)
                      + derived.interest_entry_oid_adjustments[i] + derived.interest_entry_abp_adjustments[i])
        if reductions > derived.interest_entry_listed_amounts[i]:
            issues.append(ValidationIssue("ENTRY_REDUCTIONS_EXCEED_INTEREST", BLOCKING, path,
                                          f"{path}: nominee, accrued interest, OID and ABP reductions exceed the interest listed on line 1."))
        # OID_ADJUSTMENT_EXCEEDS_OID
        if e.form_type == FORM_OID:
            cap = max(ZERO, _z(e.oid_box1_original_issue_discount) + _z(e.oid_box8_treasury_oid))
            if derived.interest_entry_oid_adjustments[i] > cap:
                issues.append(ValidationIssue("OID_ADJUSTMENT_EXCEEDS_OID", BLOCKING, path,
                                              f"{path}: OID adjustment exceeds box 1 + box 8 OID."))
        # TAXPAYER_COMPUTED_ADJUSTMENT
        if _z(e.taxpayer_abp_adjustment) > 0 or _z(e.taxpayer_oid_adjustment) > 0:
            issues.append(ValidationIssue("TAXPAYER_COMPUTED_ADJUSTMENT", WARNING, path,
                                          "只有付款人申報總額時才可在本表減少；付款人已申報抵減後淨額的債券不得再減。"))

    # BOND_PREMIUM_EXCEEDS_INTEREST
    if derived.bond_premium_excess_total > 0:
        issues.append(ValidationIssue("BOND_PREMIUM_EXCEEDS_INTEREST", WARNING, "bond_premium_excess_total",
                                      "超過利息的溢價攤銷未在本表扣減，請另依 Regulations section 1.171-2(a)(4) 處理。"))
    # TIPS_DEFLATION_EXCEEDS_INTEREST
    if derived.tips_deflation_excess_total > 0:
        issues.append(ValidationIssue("TIPS_DEFLATION_EXCEEDS_INTEREST", WARNING, "tips_deflation_excess_total",
                                      "1099-OID box 8 的通縮調整超過同一筆利息與 OID 的部分未在本表扣減。"))
    # LINE_3_EXCEEDS_LINE_2
    if result.line_3_excludable_savings_bond_interest > result.line_2_interest_total:
        issues.append(ValidationIssue("LINE_3_EXCEEDS_LINE_2", BLOCKING, "line_3_excludable_savings_bond_interest",
                                      "Form 8815 excludable interest (line 3) exceeds line 2."))
    # NEGATIVE_FORM_8815_EXCLUSION
    f8815 = external_values.get("form_8815.line_14")
    if f8815 is not None and f8815 < 0:
        issues.append(ValidationIssue("NEGATIVE_FORM_8815_EXCLUSION", BLOCKING, "form_8815.line_14",
                                      "form_8815.line_14 cannot be negative."))
    # DIVIDEND_NOMINEE_EXCEEDS_AMOUNT
    for i, e in enumerate(de):
        if e.nominee_amount is not None and e.nominee_amount > _z(e.box1a_ordinary_dividends):
            p = f"ordinary_dividend_entries[{i}]"
            issues.append(ValidationIssue("DIVIDEND_NOMINEE_EXCEEDS_AMOUNT", BLOCKING, p,
                                          f"{p}: nominee_amount exceeds box1a_ordinary_dividends."))
    # SELLER_FINANCED_BUYER_INFO_MISSING
    for i, e in enumerate(iwf):
        if e.is_seller_financed_residence is True and (e.buyer_ssn is None or e.buyer_address is None):
            p = f"interest_without_form_entries[{i}]"
            issues.append(ValidationIssue("SELLER_FINANCED_BUYER_INFO_MISSING", WARNING, p,
                                          "未列出買方姓名、地址與 SSN 可能被罰 $50。"))
    # FBAR_WITHOUT_FOREIGN_ACCOUNT
    if inputs.fbar_filing_required is True and inputs.has_foreign_financial_account is not True:
        issues.append(ValidationIssue("FBAR_WITHOUT_FOREIGN_ACCOUNT", BLOCKING, "fbar_filing_required",
                                      "fbar_filing_required is true but has_foreign_financial_account is not true."))
    # FBAR_COUNTRIES_MISSING
    if result.line_7a_q2_fbar_required == "Yes" and result.line_7b_fbar_countries == []:
        issues.append(ValidationIssue("FBAR_COUNTRIES_MISSING", BLOCKING, "fbar_foreign_countries",
                                      "FinCEN Form 114 is required but no foreign country is listed for line 7b."))
    # FBAR_COUNTRIES_WITHOUT_REQUIREMENT
    if inputs.fbar_foreign_countries != [] and result.line_7a_q2_fbar_required != "Yes":
        issues.append(ValidationIssue("FBAR_COUNTRIES_WITHOUT_REQUIREMENT", WARNING, "fbar_foreign_countries",
                                      "不需申報 FinCEN Form 114 時，所列國家不會填入表上。"))
    # POSSIBLE_DUPLICATE_INTEREST_ENTRY
    gross = derived.interest_entry_gross_amounts
    for j in range(len(ie)):
        for i in range(j):
            a, b = ie[i], ie[j]
            if (a.form_type == b.form_type
                    and a.payer_name.strip().lower() == b.payer_name.strip().lower()
                    and a.account_number is not None and b.account_number is not None
                    and a.account_number.strip() == b.account_number.strip()
                    and gross[i] == gross[j]):
                p = f"interest_income_entries[{j}]"
                issues.append(ValidationIssue("POSSIBLE_DUPLICATE_INTEREST_ENTRY", WARNING, p,
                                              f"{p} may duplicate interest_income_entries[{i}] (same payer, account and amount)."))
                break
    # POSSIBLE_DUPLICATE_DIVIDEND_ENTRY
    for j in range(len(de)):
        for i in range(j):
            a, b = de[i], de[j]
            if (a.payer_name.strip().lower() == b.payer_name.strip().lower()
                    and a.account_number is not None and b.account_number is not None
                    and a.account_number.strip() == b.account_number.strip()
                    and _z(a.box1a_ordinary_dividends) == _z(b.box1a_ordinary_dividends)):
                p = f"ordinary_dividend_entries[{j}]"
                issues.append(ValidationIssue("POSSIBLE_DUPLICATE_DIVIDEND_ENTRY", WARNING, p,
                                              f"{p} may duplicate ordinary_dividend_entries[{i}] (same payer, account and amount)."))
                break
    return issues
