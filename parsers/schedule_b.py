import os
import re
import json
from typing import Dict, Any, List

from processors.base_parser import BaseLLMParser


_SCHEMA_PATH = os.path.abspath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "docs", "how_to_fill_forms_docs", "schedule_b", "schema_v1.json",
    )
)


def _load_inputs() -> List[Dict[str, Any]]:
    with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f).get("inputs", [])


def _nullable_attributes(type_str: str) -> List[str]:
    """從 `array<object{a: number|null, ...}>` 這類型別字串取出可為 null 的屬性名稱。"""
    m = re.search(r"object\{(.*)\}", type_str or "")
    if not m:
        return []
    attrs = []
    for part in m.group(1).split(","):
        if ":" not in part:
            continue
        name, typ = part.split(":", 1)
        if "null" in typ:
            attrs.append(name.strip())
    return attrs


class ScheduleBLLMParser(BaseLLMParser):
    def get_schema_path(self) -> str:
        return _SCHEMA_PATH

    def get_form_name(self) -> str:
        return "Schedule B (Form 1040) Interest and Ordinary Dividends"

    def get_custom_rules(self) -> List[str]:
        inputs = _load_inputs()

        null_fields = [
            f["id"] for f in inputs
            if f.get("source_kind") == "taxpayer_attested" or f.get("required") is False
        ]
        nested_rules = []
        for f in inputs:
            attrs = _nullable_attributes(f.get("type", ""))
            if attrs:
                nested_rules.append(f"`{f['id']}` 每一筆的 " + "、".join(f"`{a}`" for a in attrs))

        rules = [
            "以下欄位若文件中找不到相關資訊，布林與數值一律填 null（不要填 0 或 0.00，也不要填 false），"
            "陣列欄位若沒有任何項目則填 []：" + "、".join(f"`{x}`" for x in null_fields) + "。"
            "此規則優先於上方「數值欄位無資訊填 0.00」的通用規範。",
        ]
        if nested_rules:
            rules.append(
                "陣列中每一筆物件的下列屬性，若該表單或文件上沒有出現對應的值，填 null，不要填 0："
                + "；".join(nested_rules) + "。"
            )
        rules += [
            "只填文件中明確出現的資訊，不要推測或自行計算文件沒有寫的值。",
            "每一份 Form 1099-INT／1099-OID（含合併 1099 中的對應段落與券商替代報表）在 `interest_income_entries` 列一筆；"
            "每一份 Form 1099-DIV 在 `ordinary_dividend_entries` 列一筆。同一帳號的同一筆金額出現在多份文件只列一次，帳號不同就分別列。",
            "`form_type` 只能填 \"1099-INT\" 或 \"1099-OID\"；屬於另一種表單的 box 屬性填 null。",
            "每一份 Schedule K-1（Form 1065、Form 1120-S、Form 1041）在 `schedule_k1_entries` 列一筆，不要放進 `interest_income_entries` 或 `ordinary_dividend_entries`。"
            "`k1_form` 只能填 \"1065\"、\"1120-S\"、\"1041\" 之一；`entity_name` 填 K-1 Part I 的實體名稱，`entity_ein` 填該實體 EIN。"
            "`interest_income` 取 Form 1065 K-1 box 5、Form 1120-S K-1 box 4、Form 1041 K-1 box 1；"
            "`ordinary_dividends` 取 Form 1065 K-1 box 6a、Form 1120-S K-1 box 5a、Form 1041 K-1 box 2a；"
            "`ptep_dividend_amount` 是 ordinary_dividends 中屬於以前年度已課稅盈餘（PTEP）而可排除的金額（Form 1065 依 Schedule K-3 Part V；Form 1120-S 依股東自己的 PTEP 帳戶；Form 1041 不適用），文件沒寫就填 null。"
            "不要填合格股利（Form 1065 box 6b／Form 1120-S box 5b／Form 1041 box 2b）、Form 1065 box 6c 股利等值、免稅利息（Form 1065 box 18 code A、Form 1120-S box 16 code A）、扣繳稅款或投資收入資訊碼。",
            "金額可以是負數（例如 1099-OID box 8 的通縮調整），照文件原樣填入，不要取絕對值。",
            "`tax_year` 填整數年度，例如 2025。",
        ]
        return rules

    def get_example_json(self) -> Dict[str, Any]:
        return {
            "taxpayer_name": "Jordan Lee",
            "taxpayer_ssn": "123-45-6789",
            "tax_year": 2025,
            "interest_income_entries": [
                {
                    "payer_name": "First Community Bank",
                    "form_type": "1099-INT",
                    "account_number": "XXXX4521",
                    "int_box1_interest_income": 1250.40,
                    "int_box3_savings_bond_treasury_interest": None,
                    "int_box10_market_discount": None,
                    "int_box11_bond_premium": None,
                    "int_box12_treasury_bond_premium": None,
                    "oid_box1_original_issue_discount": None,
                    "oid_box2_other_periodic_interest": None,
                    "oid_box2_is_tax_exempt": None,
                    "oid_box5_market_discount": None,
                    "oid_box6_acquisition_premium": None,
                    "oid_box8_treasury_oid": None,
                    "oid_box10_bond_premium": None,
                    "nominee_amount": None,
                    "accrued_interest_paid": None,
                    "taxpayer_abp_adjustment": None,
                    "taxpayer_oid_adjustment": None,
                },
                {
                    "payer_name": "Example Brokerage LLC",
                    "form_type": "1099-OID",
                    "account_number": "88-1234567",
                    "int_box1_interest_income": None,
                    "int_box3_savings_bond_treasury_interest": None,
                    "int_box10_market_discount": None,
                    "int_box11_bond_premium": None,
                    "int_box12_treasury_bond_premium": None,
                    "oid_box1_original_issue_discount": 310.00,
                    "oid_box2_other_periodic_interest": 45.25,
                    "oid_box2_is_tax_exempt": False,
                    "oid_box5_market_discount": None,
                    "oid_box6_acquisition_premium": None,
                    "oid_box8_treasury_oid": None,
                    "oid_box10_bond_premium": None,
                    "nominee_amount": None,
                    "accrued_interest_paid": None,
                    "taxpayer_abp_adjustment": None,
                    "taxpayer_oid_adjustment": None,
                },
            ],
            "interest_without_form_entries": [],
            "ordinary_dividend_entries": [
                {
                    "payer_name": "Example Brokerage LLC",
                    "account_number": "88-1234567",
                    "box1a_ordinary_dividends": 820.75,
                    "nominee_amount": None,
                }
            ],
            "schedule_k1_entries": [
                {
                    "entity_name": "Maple Street Partners LP",
                    "k1_form": "1065",
                    "entity_ein": "12-3456789",
                    "interest_income": 140.00,
                    "ordinary_dividends": 95.50,
                    "ptep_dividend_amount": None,
                }
            ],
            "has_foreign_financial_account": None,
            "fbar_filing_required": None,
            "fbar_foreign_countries": [],
            "foreign_trust_distribution_or_grantor_or_transferor": None,
        }
