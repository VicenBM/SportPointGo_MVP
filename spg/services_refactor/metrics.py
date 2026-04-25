import json

POSITIVE_PARQ_VALUES = {"yes", "y", "si", "sí", "true", "1"}
MALE_GENDER_VALUES = {"male", "man", "masculino", "hombre"}
FEMALE_GENDER_VALUES = {"female", "woman", "femenino", "mujer"}


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_gender(gender):
    normalized = str(gender or "").strip().lower()
    if normalized in MALE_GENDER_VALUES:
        return "male"
    if normalized in FEMALE_GENDER_VALUES:
        return "female"
    if normalized:
        return "other"
    return None


def calculate_bmi(weight: float, height_cm: float) -> float:
    """Weight in kg, height in cm. Returns BMI."""
    weight = _safe_float(weight)
    height_cm = _safe_float(height_cm)
    if weight is None or height_cm is None or height_cm <= 0:
        return None
    height_m = height_cm / 100
    return round(weight / (height_m ** 2), 2)


def calculate_whr(waist: float, hip: float) -> float:
    """Waist and Hip in cm. Returns Waist-to-Hip Ratio."""
    waist = _safe_float(waist)
    hip = _safe_float(hip)
    if waist is None or hip is None or hip <= 0:
        return None
    return round(waist / hip, 2)


def calculate_whtr(waist: float, height_cm: float) -> float:
    """Waist and Height in cm. Returns Waist-to-Height Ratio."""
    waist = _safe_float(waist)
    height_cm = _safe_float(height_cm)
    if waist is None or height_cm is None or height_cm <= 0:
        return None
    return round(waist / height_cm, 2)


def get_risk_assessment(whr, gender):
    """
    Returns risk level based on WHR and Gender.
    Men: Low <= 0.90, Moderate 0.91-0.95, High > 0.95
    Women: Low <= 0.80, Moderate 0.81-0.85, High > 0.85
    """
    whr = _safe_float(whr)
    normalized_gender = normalize_gender(gender)
    if whr is None:
        return None

    if normalized_gender == "male":
        if whr <= 0.90:
            return "Bajo"
        if whr <= 0.95:
            return "Moderado"
        return "Alto"
    if normalized_gender == "female":
        if whr <= 0.80:
            return "Bajo"
        if whr <= 0.85:
            return "Moderado"
        return "Alto"
    return "Sin clasificar"


def get_whtr_status(whtr):
    """Threshold >= 0.5 indicates increased health risk."""
    whtr = _safe_float(whtr)
    if whtr is None:
        return None
    if whtr >= 0.5:
        return "En riesgo"
    return "Adecuado"


def parse_parq(parq_json_str):
    """Parses PAR-Q JSON and returns if user needs medical clearance."""
    if not parq_json_str:
        return False
    try:
        data = parq_json_str if isinstance(parq_json_str, dict) else json.loads(parq_json_str)
        return any(str(value).strip().lower() in POSITIVE_PARQ_VALUES for value in data.values())
    except (TypeError, ValueError, AttributeError):
        return False


def build_body_composition_snapshot(measurement, physical_data=None):
    measurement = measurement or {}
    physical_data = physical_data or {}
    bmi = calculate_bmi(measurement.get("weight"), physical_data.get("height"))
    whr = calculate_whr(measurement.get("waist"), measurement.get("hip"))
    whtr = calculate_whtr(measurement.get("waist"), physical_data.get("height"))
    whr_risk = get_risk_assessment(whr, physical_data.get("gender"))
    whtr_status = get_whtr_status(whtr)

    return {
        "bmi": bmi,
        "whr": whr,
        "whr_risk": whr_risk,
        "whtr": whtr,
        "whtr_status": whtr_status,
        "has_central_risk": whr_risk in {"Moderado", "Alto"} or whtr_status == "En riesgo",
    }
