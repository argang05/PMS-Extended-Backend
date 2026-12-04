from rest_framework.exceptions import ValidationError

SWOT_FIELDS = ("strength", "weakness", "opportunity", "threat")
SWOT_MAX_LENGTH = 10000
SWOT_EVALUATORS = ("rm", "skip")

def empty_swot():
    return {field: "" for field in SWOT_FIELDS}

def normalize_swot(value, required=False):
    if not isinstance(value, dict):
        raise ValidationError({"swot": "SWOT analysis must be an object."})
    errors = {}
    normalized = empty_swot()
    unknown_fields = set(value.keys()) - set(SWOT_FIELDS)
    if unknown_fields:
        errors["unknown_fields"] = f"Unsupported SWOT fields: {', '.join(sorted(map(str, unknown_fields)))}."
    for field in SWOT_FIELDS:
        raw_value = value.get(field, "")
        if not isinstance(raw_value, str):
            errors[field] = "Enter a valid text response."
            continue
        answer = raw_value.strip()
        if len(answer) > SWOT_MAX_LENGTH:
            errors[field] = f"Maximum {SWOT_MAX_LENGTH} characters are allowed."
        elif required and not answer:
            errors[field] = f"{field.capitalize()} is required."
        normalized[field] = answer
    if errors:
        raise ValidationError({"swot": errors})
    return normalized

def get_evaluator_swot(assessment, evaluator):
    if evaluator not in SWOT_EVALUATORS:
        raise ValidationError("Invalid Potential evaluator.")
    stored = getattr(assessment, f"{evaluator}_swot", None)
    if not isinstance(stored, dict):
        return empty_swot()
    return {
        field: stored.get(field, "") if isinstance(stored.get(field), str) else ""
        for field in SWOT_FIELDS
    }

def prepare_evaluator_swot(assessment, evaluator, payload=None, submit=False):
    current = get_evaluator_swot(assessment, evaluator)
    if payload is None:
        return normalize_swot(current, required=submit)
    incoming = normalize_swot(payload)
    merged = {
        field: incoming[field] if field in payload else current[field]
        for field in SWOT_FIELDS
    }
    return normalize_swot(merged, required=submit)

def serialize_assessment_swot(assessment, submitted_only=True):
    if assessment is None:
        return {"rm": None, "skip": None}
    result = {}
    for evaluator in SWOT_EVALUATORS:
        submitted = getattr(assessment, f"{evaluator}_submitted", False)
        if submitted_only and not submitted:
            result[evaluator] = None
            continue
        values = get_evaluator_swot(assessment, evaluator)
        result[evaluator] = values if any(values.values()) else None
    return result

def serialize_released_swot(assessment, release):
    if assessment is None or release is None or not release.is_released_to_employee:
        return {}
    if assessment.employee_questionnaire_id != release.employee_questionnaire_id:
        return {}
    values = serialize_assessment_swot(assessment, submitted_only=True)
    result = {}
    for evaluator in SWOT_EVALUATORS:
        if getattr(release, f"show_{evaluator}_swot", False) and values[evaluator] is not None:
            result[evaluator] = values[evaluator]
    return result