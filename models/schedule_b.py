"""Schedule B (Form 1040) data models.

Inputs are expected to be already normalized by
``pipeline_automation_test.validators.schedule_b.normalize_inputs`` (empty values
replaced by ``None`` / ``when_missing.value``, numbers as ``Decimal``, strings stripped).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

CENT = Decimal("0.01")

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(_BASE_DIR, "docs", "how_to_fill_forms_docs", "schedule_b", "schema_v1.json")


@lru_cache(maxsize=1)
def load_schema() -> Dict[str, Any]:
    """The draft schema is the single source of truth for input types, when_missing,
    supported tax years and external-dependency placeholders."""
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def format_amount(value: Optional[Decimal]) -> Optional[str]:
    """C-6: round half up to cents, output as string, never "-0.00"."""
    if value is None:
        return None
    q = Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
    if q == 0:
        return "0.00"
    return f"{q:.2f}"


@dataclass
class ValidationIssue:
    code: str
    severity: str  # "blocking" | "warning"
    id: Optional[str]
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "severity": self.severity, "id": self.id, "message": self.message}


@dataclass
class InterestIncomeEntry:
    payer_name: str
    form_type: str
    account_number: Optional[str] = None
    int_box1_interest_income: Optional[Decimal] = None
    int_box3_savings_bond_treasury_interest: Optional[Decimal] = None
    int_box10_market_discount: Optional[Decimal] = None
    int_box11_bond_premium: Optional[Decimal] = None
    int_box12_treasury_bond_premium: Optional[Decimal] = None
    oid_box1_original_issue_discount: Optional[Decimal] = None
    oid_box2_other_periodic_interest: Optional[Decimal] = None
    oid_box2_is_tax_exempt: Optional[bool] = None
    oid_box5_market_discount: Optional[Decimal] = None
    oid_box6_acquisition_premium: Optional[Decimal] = None
    oid_box8_treasury_oid: Optional[Decimal] = None
    oid_box10_bond_premium: Optional[Decimal] = None
    nominee_amount: Optional[Decimal] = None
    accrued_interest_paid: Optional[Decimal] = None
    taxpayer_abp_adjustment: Optional[Decimal] = None
    taxpayer_oid_adjustment: Optional[Decimal] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "InterestIncomeEntry":
        names = cls.__dataclass_fields__.keys()
        return cls(**{k: d.get(k) for k in names})


@dataclass
class InterestWithoutFormEntry:
    payer_name: str
    amount: Decimal
    is_seller_financed_residence: Optional[bool] = None
    buyer_ssn: Optional[str] = None
    buyer_address: Optional[str] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "InterestWithoutFormEntry":
        names = cls.__dataclass_fields__.keys()
        return cls(**{k: d.get(k) for k in names})


@dataclass
class OrdinaryDividendEntry:
    payer_name: str
    account_number: Optional[str] = None
    box1a_ordinary_dividends: Optional[Decimal] = None
    nominee_amount: Optional[Decimal] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "OrdinaryDividendEntry":
        names = cls.__dataclass_fields__.keys()
        return cls(**{k: d.get(k) for k in names})


@dataclass
class ScheduleK1Entry:
    entity_name: str
    k1_form: str
    entity_ein: Optional[str] = None
    interest_income: Optional[Decimal] = None
    ordinary_dividends: Optional[Decimal] = None
    ptep_dividend_amount: Optional[Decimal] = None

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ScheduleK1Entry":
        names = cls.__dataclass_fields__.keys()
        return cls(**{k: d.get(k) for k in names})


@dataclass
class ScheduleBInputs:
    taxpayer_name: str
    taxpayer_ssn: str
    tax_year: int
    interest_income_entries: List[InterestIncomeEntry] = field(default_factory=list)
    interest_without_form_entries: List[InterestWithoutFormEntry] = field(default_factory=list)
    ordinary_dividend_entries: List[OrdinaryDividendEntry] = field(default_factory=list)
    schedule_k1_entries: List[ScheduleK1Entry] = field(default_factory=list)
    has_foreign_financial_account: bool = False
    fbar_filing_required: bool = False
    fbar_foreign_countries: List[str] = field(default_factory=list)
    foreign_trust_distribution_or_grantor_or_transferor: bool = False

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ScheduleBInputs":
        return cls(
            taxpayer_name=d.get("taxpayer_name"),
            taxpayer_ssn=d.get("taxpayer_ssn"),
            tax_year=d.get("tax_year"),
            interest_income_entries=[InterestIncomeEntry.from_dict(e) for e in (d.get("interest_income_entries") or [])],
            interest_without_form_entries=[InterestWithoutFormEntry.from_dict(e) for e in (d.get("interest_without_form_entries") or [])],
            ordinary_dividend_entries=[OrdinaryDividendEntry.from_dict(e) for e in (d.get("ordinary_dividend_entries") or [])],
            schedule_k1_entries=[ScheduleK1Entry.from_dict(e) for e in (d.get("schedule_k1_entries") or [])],
            has_foreign_financial_account=bool(d.get("has_foreign_financial_account")),
            fbar_filing_required=bool(d.get("fbar_filing_required")),
            fbar_foreign_countries=list(d.get("fbar_foreign_countries") or []),
            foreign_trust_distribution_or_grantor_or_transferor=bool(d.get("foreign_trust_distribution_or_grantor_or_transferor")),
        )


@dataclass
class InterestPayerRow:
    row_type: str
    label: str
    amount: Decimal
    buyer_ssn: Optional[str] = None
    buyer_address: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "row_type": self.row_type,
            "label": self.label,
            "amount": format_amount(self.amount),
            "buyer_ssn": self.buyer_ssn,
            "buyer_address": self.buyer_address,
        }


@dataclass
class DividendPayerRow:
    row_type: str
    label: str
    amount: Decimal

    def to_dict(self) -> Dict[str, Any]:
        return {"row_type": self.row_type, "label": self.label, "amount": format_amount(self.amount)}


@dataclass
class ScheduleBDerived:
    interest_entry_gross_amounts: List[Decimal]
    interest_entry_listed_amounts: List[Decimal]
    tips_deflation_excess_total: Decimal
    interest_entry_abp_adjustments: List[Decimal]
    bond_premium_excess_total: Decimal
    interest_entry_oid_adjustments: List[Decimal]
    seller_financed_interest_total: Decimal
    other_interest_without_form_total: Decimal
    k1_interest_total: Decimal
    line_1_subtotal: Decimal
    interest_nominee_total: Decimal
    accrued_interest_total: Decimal
    oid_adjustment_total: Decimal
    abp_adjustment_total: Decimal
    k1_dividend_listed_amounts: List[Decimal]
    k1_dividend_total: Decimal
    dividend_subtotal: Decimal
    dividend_nominee_total: Decimal
    part_iii_required: bool
    schedule_b_required: bool

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for name in self.__dataclass_fields__:
            v = getattr(self, name)
            if isinstance(v, bool):
                out[name] = v
            elif isinstance(v, list):
                out[name] = [format_amount(x) for x in v]
            else:
                out[name] = format_amount(v)
        return out


@dataclass
class ScheduleBResult:
    line_1_interest_payer_rows: List[InterestPayerRow]
    line_2_interest_total: Decimal
    line_3_excludable_savings_bond_interest: Decimal
    line_4_taxable_interest: Decimal
    line_5_dividend_payer_rows: List[DividendPayerRow]
    line_6_ordinary_dividends: Decimal
    line_7a_q1_foreign_account: str
    line_7a_q2_fbar_required: Optional[str]
    line_7b_fbar_countries: List[str]
    line_8_foreign_trust: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "line_1_interest_payer_rows": [r.to_dict() for r in self.line_1_interest_payer_rows],
            "line_2_interest_total": format_amount(self.line_2_interest_total),
            "line_3_excludable_savings_bond_interest": format_amount(self.line_3_excludable_savings_bond_interest),
            "line_4_taxable_interest": format_amount(self.line_4_taxable_interest),
            "line_5_dividend_payer_rows": [r.to_dict() for r in self.line_5_dividend_payer_rows],
            "line_6_ordinary_dividends": format_amount(self.line_6_ordinary_dividends),
            "line_7a_q1_foreign_account": self.line_7a_q1_foreign_account,
            "line_7a_q2_fbar_required": self.line_7a_q2_fbar_required,
            "line_7b_fbar_countries": list(self.line_7b_fbar_countries),
            "line_8_foreign_trust": self.line_8_foreign_trust,
        }


RESULT_FIELD_IDS = list(ScheduleBResult.__dataclass_fields__.keys())
DERIVED_OBJECT_IDS = list(ScheduleBDerived.__dataclass_fields__.keys())
