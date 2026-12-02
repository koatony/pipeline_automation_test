"""Schedule B (Form 1040) processor: parser -> validator -> calculator."""
from __future__ import annotations

from typing import Any, Dict, Optional

from pipeline_automation_test.calculators.schedule_b import calculate_schedule_b
from pipeline_automation_test.models.schedule_b import (
    DERIVED_OBJECT_IDS,
    RESULT_FIELD_IDS,
    ScheduleBInputs,
)
from pipeline_automation_test.validators.schedule_b import (
    BLOCKING,
    assumed_default_issues,
    normalize_external,
    normalize_inputs,
    validate_rules,
)


def _empty_state(issues, pending=None) -> Dict[str, Any]:
    return {
        "is_blocked": True,
        "validation_issues": [i.to_dict() for i in issues],
        "result_fields": {k: None for k in RESULT_FIELD_IDS},
        "derived_objects": {k: None for k in DERIVED_OBJECT_IDS},
        "pending_external_dependencies": pending or [],
    }


def calculate(inputs: dict, external_results: dict | None = None) -> dict:
    inputs = inputs or {}
    norm, issues = normalize_inputs(inputs)
    ext, ext_issues = normalize_external(external_results)
    issues.extend(ext_issues)

    # C-8 rule 5: "always" confirmations are emitted even when blocked
    always_issues = assumed_default_issues(inputs, norm, phase="always")

    if any(i.severity == BLOCKING for i in issues):
        # blocked before calculation: conditional confirmations are not evaluated
        return _empty_state(issues + always_issues)

    model = ScheduleBInputs.from_dict(norm)
    derived, result, pending = calculate_schedule_b(model, ext)

    issues.extend(validate_rules(model, derived, result, ext))
    issues.extend(always_issues)
    # conditional confirmations: judged on the (possibly discarded) calculation result
    issues.extend(assumed_default_issues(inputs, norm, phase="conditional"))

    if any(i.severity == BLOCKING for i in issues):
        return _empty_state(issues, pending)

    return {
        "is_blocked": False,
        "validation_issues": [i.to_dict() for i in issues],
        "result_fields": result.to_dict(),
        "derived_objects": derived.to_dict(),
        "pending_external_dependencies": pending,
    }


def extract_and_calculate(document_context: str, model_name: str | None = None,
                          external_results: dict | None = None) -> dict:
    from pipeline_automation_test.parsers.schedule_b import ScheduleBLLMParser

    parser = ScheduleBLLMParser(model_name=model_name)
    extracted_inputs, prompt_sent, llm_raw_out = parser.parse(document_context)
    final_state = calculate(extracted_inputs or {}, external_results)
    return {
        "extracted_inputs": extracted_inputs,
        "final_state": final_state,
        "prompt_sent": prompt_sent,
        "llm_raw_out": llm_raw_out,
    }
