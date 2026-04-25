import json
import sqlite3
from datetime import date, datetime

from spg.db import db_session, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.common import ServiceResult, safe_json_loads
from spg.services_refactor.metrics import (
    calculate_bmi,
    calculate_whr,
    calculate_whtr,
    get_risk_assessment,
    get_whtr_status,
    normalize_gender,
)
from spg.services_refactor.user import get_user_data, has_coach_client_link
from spg.services_refactor.validation import ValidationError, clean_text, parse_float, parse_int, parse_iso_date

SEX_LABELS = {
    "female": "Femenino",
    "male": "Masculino",
    "other": "Otro",
}

METRIC_DEFINITIONS = {
    "weight_kg": {"label": "Peso corporal", "section": "composition", "unit": "kg", "order": 10},
    "height_cm": {"label": "Talla", "section": "composition", "unit": "cm", "order": 20},
    "waist_cm": {"label": "Cintura", "section": "composition", "unit": "cm", "order": 30},
    "hip_cm": {"label": "Cadera", "section": "composition", "unit": "cm", "order": 40},
    "bmi": {"label": "IMC", "section": "composition", "unit": "", "order": 50, "derived": True},
    "fat_mass_kg": {"label": "Peso graso", "section": "composition", "unit": "kg", "order": 60, "derived": True},
    "lean_mass_kg": {"label": "Masa magra", "section": "composition", "unit": "kg", "order": 70, "derived": True},
    "bmr_mifflin": {"label": "TMB (Mifflin-St Jeor)", "section": "composition", "unit": "kcal", "order": 80, "derived": True},
    "whr": {"label": "ICC", "section": "composition", "unit": "", "order": 90, "derived": True},
    "whtr": {"label": "ICE", "section": "composition", "unit": "", "order": 100, "derived": True},
    "chest_mm": {"label": "Pectoral", "section": "skinfolds", "unit": "mm", "order": 110},
    "triceps_mm": {"label": "Tríceps", "section": "skinfolds", "unit": "mm", "order": 120},
    "suprailiac_mm": {"label": "Suprailiaco", "section": "skinfolds", "unit": "mm", "order": 130},
    "abdominal_mm": {"label": "Abdominal", "section": "skinfolds", "unit": "mm", "order": 140},
    "subscapular_mm": {"label": "Subescapular", "section": "skinfolds", "unit": "mm", "order": 150},
    "midaxillary_mm": {"label": "Axilar medio", "section": "skinfolds", "unit": "mm", "order": 160},
    "thigh_mm": {"label": "Muslo medial", "section": "skinfolds", "unit": "mm", "order": 170},
    "jp7_sum_mm": {"label": "Σ 7 pliegues", "section": "skinfolds", "unit": "mm", "order": 180, "derived": True},
    "body_fat_pct_jp7": {"label": "% Grasa (JP7·Siri)", "section": "skinfolds", "unit": "%", "order": 190, "derived": True},
    "resting_hr_bpm": {"label": "FC reposo", "section": "cardio", "unit": "ppm", "order": 210},
    "hr_max_theoretical": {"label": "FC máx teórica", "section": "cardio", "unit": "ppm", "order": 220, "derived": True},
    "systolic_bp_mmhg": {"label": "TA Sistólica", "section": "cardio", "unit": "mmHg", "order": 230},
    "diastolic_bp_mmhg": {"label": "TA Diastólica", "section": "cardio", "unit": "mmHg", "order": 240},
    "heart_rate_reserve": {"label": "RFC (Karvonen)", "section": "cardio", "unit": "ppm", "order": 250, "derived": True},
    "push_ups_60_reps": {"label": "Push-ups 60\"", "section": "fitness", "unit": "reps", "order": 310},
    "sit_and_reach_cm": {"label": "Sit and Reach", "section": "fitness", "unit": "cm", "order": 320},
    "cooper_km": {"label": "Test Cooper", "section": "fitness", "unit": "km", "order": 330},
    "vo2max_cooper": {"label": "VO2max (Cooper)", "section": "fitness", "unit": "ml/kg/min", "order": 340, "derived": True},
    "step_test_3min_hr": {"label": "Step Test 3 min", "section": "fitness", "unit": "ppm", "order": 350},
    "handgrip_right_kg": {"label": "Handgrip dcho", "section": "fitness", "unit": "kg", "order": 360},
    "handgrip_left_kg": {"label": "Handgrip izdo", "section": "fitness", "unit": "kg", "order": 370},
    "single_leg_balance_s": {"label": "Equilibrio monopodal", "section": "fitness", "unit": "s", "order": 380},
    "y_balance_cm": {"label": "Y-Balance Test", "section": "fitness", "unit": "cm", "order": 390},
    "squat_5rm_kg": {"label": "Sentadilla (5 rep)", "section": "strength", "unit": "kg", "order": 410},
    "squat_1rm_est": {"label": "Sentadilla 1RM est.", "section": "strength", "unit": "kg", "order": 420, "derived": True},
    "bench_press_5rm_kg": {"label": "Press banca (5 rep)", "section": "strength", "unit": "kg", "order": 430},
    "bench_press_1rm_est": {"label": "Press banca 1RM est.", "section": "strength", "unit": "kg", "order": 440, "derived": True},
    "lat_pulldown_5rm_kg": {"label": "Jalón supino (5 rep)", "section": "strength", "unit": "kg", "order": 450},
    "lat_pulldown_1rm_est": {"label": "Jalón supino 1RM est.", "section": "strength", "unit": "kg", "order": 460, "derived": True},
    "shoulder_press_5rm_kg": {"label": "Press hombro (5 rep)", "section": "strength", "unit": "kg", "order": 470},
    "shoulder_press_1rm_est": {"label": "Press hombro 1RM est.", "section": "strength", "unit": "kg", "order": 480, "derived": True},
}

TRACKING_COLUMNS = [
    ("weight_kg", "Peso (kg)"),
    ("bmi", "IMC"),
    ("body_fat_pct_jp7", "% Grasa"),
    ("fat_mass_kg", "Masa grasa (kg)"),
    ("lean_mass_kg", "Masa magra (kg)"),
    ("resting_hr_bpm", "FC reposo"),
    ("vo2max_cooper", "VO2max"),
    ("cooper_km", "Cooper (km)"),
    ("push_ups_60_reps", "Push-ups 60\""),
    ("sit_and_reach_cm", "Sit & Reach"),
    ("handgrip_right_kg", "Handgrip dcho"),
    ("single_leg_balance_s", "Equilibrio mono."),
    ("squat_5rm_kg", "Sentadilla 5RM"),
    ("bench_press_5rm_kg", "Press banca 5RM"),
    ("lat_pulldown_5rm_kg", "Jalón supino 5RM"),
    ("shoulder_press_5rm_kg", "Press hombro 5RM"),
    ("waist_cm", "Cintura"),
    ("hip_cm", "Cadera"),
    ("whr", "ICC"),
]

SECTION_LABELS = {
    "composition": "Composición corporal",
    "skinfolds": "Pliegues",
    "cardio": "Cardiovascular",
    "fitness": "Condición física",
    "strength": "Fuerza",
}


def _normalize_optional_date(value, *, field_label):
    if value is None or str(value).strip() == "":
        return None
    return parse_iso_date(value, field_label=field_label)


def _normalize_optional_text(value, *, field_label, max_length=500, multiline=False):
    return clean_text(
        value,
        field_label=field_label,
        max_length=max_length,
        multiline=multiline,
    )


def _safe_round(value, decimals=2):
    if value is None:
        return None
    return round(float(value), decimals)


def _format_value(value, unit=""):
    if value is None or value == "":
        return "N/D"
    if isinstance(value, float):
        text = f"{value:.2f}".rstrip("0").rstrip(".")
    else:
        text = str(value)
    return f"{text} {unit}".strip()


def _format_date(value):
    if not value:
        return "N/D"
    try:
        return datetime.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def _calculate_age_years(birth_date, assessed_at):
    if not birth_date or not assessed_at:
        return None
    born = date.fromisoformat(str(birth_date))
    assessed = date.fromisoformat(str(assessed_at))
    years = assessed.year - born.year
    if (assessed.month, assessed.day) < (born.month, born.day):
        years -= 1
    return years


def _calculate_body_fat_jp7(sum7, age_years, sex):
    if sum7 is None or age_years is None or not sex:
        return None
    if sex == "male":
        density = 1.112 - (0.00043499 * sum7) + (0.00000055 * (sum7 ** 2)) - (0.00028826 * age_years)
    elif sex == "female":
        density = 1.097 - (0.00046971 * sum7) + (0.00000056 * (sum7 ** 2)) - (0.00012828 * age_years)
    else:
        return None
    if density <= 0:
        return None
    return _safe_round((495 / density) - 450, 2)


def _calculate_bmr(weight_kg, height_cm, age_years, sex):
    if weight_kg is None or height_cm is None or age_years is None or not sex:
        return None
    if sex == "male":
        return _safe_round((10 * weight_kg) + (6.25 * height_cm) - (5 * age_years) + 5, 0)
    if sex == "female":
        return _safe_round((10 * weight_kg) + (6.25 * height_cm) - (5 * age_years) - 161, 0)
    return None


def _calculate_vo2max_from_cooper(cooper_km):
    if cooper_km is None:
        return None
    distance_m = cooper_km * 1000
    return _safe_round((distance_m - 504.9) / 44.73, 2)


def _estimate_one_rm(weight_5rm):
    if weight_5rm is None:
        return None
    return _safe_round(weight_5rm * (1 + 5 / 30), 1)


def _classify_bmi(bmi):
    if bmi is None:
        return None
    if bmi < 18.5:
        return "Bajo peso"
    if bmi < 25:
        return "Normopeso"
    if bmi < 30:
        return "Sobrepeso"
    if bmi < 35:
        return "Obesidad grado I"
    return "Obesidad grado II+"


def _classify_body_fat(body_fat_pct, sex):
    normalized_sex = normalize_gender(sex)
    if body_fat_pct is None or normalized_sex not in {"male", "female"}:
        return None
    if normalized_sex == "male":
        if body_fat_pct < 6:
            return "Esencial"
        if body_fat_pct < 14:
            return "Atleta"
        if body_fat_pct < 18:
            return "Fitness"
        if body_fat_pct < 25:
            return "Aceptable"
        return "Obesidad"
    if body_fat_pct < 14:
        return "Esencial"
    if body_fat_pct < 21:
        return "Atleta"
    if body_fat_pct < 25:
        return "Fitness"
    if body_fat_pct < 32:
        return "Aceptable"
    return "Obesidad"


def _classify_resting_hr(resting_hr_bpm):
    if resting_hr_bpm is None:
        return None
    if resting_hr_bpm < 50:
        return "Atleta"
    if resting_hr_bpm < 60:
        return "Excelente"
    if resting_hr_bpm < 70:
        return "Buena"
    if resting_hr_bpm < 80:
        return "Normal"
    return "Elevada"


def _classify_blood_pressure(systolic, diastolic):
    if systolic is None or diastolic is None:
        return None
    if systolic < 120 and diastolic < 80:
        return "Óptima"
    if systolic < 130 and diastolic < 85:
        return "Normal"
    if systolic < 140 and diastolic < 90:
        return "Normal-Alta"
    if systolic < 160 or diastolic < 100:
        return "HTA grado I"
    return "HTA grado II+"


def _classify_vo2max(vo2max, age_years, sex):
    normalized_sex = normalize_gender(sex)
    if vo2max is None or age_years is None or normalized_sex not in {"male", "female"}:
        return None

    if age_years < 30:
        age_index = 0
    elif age_years < 40:
        age_index = 1
    elif age_years < 50:
        age_index = 2
    elif age_years < 60:
        age_index = 3
    else:
        age_index = 4

    thresholds = (
        {
            "very_good": [52.4, 49.4, 46.4, 43.4, 39.5],
            "good": [46.5, 43.9, 41.0, 38.1, 35.1],
            "regular": [38.4, 35.5, 33.1, 30.2, 26.1],
        }
        if normalized_sex == "male"
        else {
            "very_good": [44.2, 41.0, 38.1, 35.7, 31.4],
            "good": [38.6, 35.7, 33.1, 30.9, 27.0],
            "regular": [31.5, 29.0, 27.0, 25.0, 22.8],
        }
    )

    if vo2max > thresholds["very_good"][age_index]:
        return "Muy bueno"
    if vo2max > thresholds["good"][age_index]:
        return "Bueno"
    if vo2max > thresholds["regular"][age_index]:
        return "Regular"
    return "Bajo"


def _classify_push_ups(repetitions, sex):
    normalized_sex = normalize_gender(sex)
    if repetitions is None or normalized_sex not in {"male", "female"}:
        return None
    if normalized_sex == "male":
        if repetitions >= 45:
            return "Excelente"
        if repetitions >= 35:
            return "Muy bueno"
        if repetitions >= 25:
            return "Bueno"
        if repetitions >= 15:
            return "Regular"
        return "Bajo"
    if repetitions >= 30:
        return "Excelente"
    if repetitions >= 22:
        return "Muy bueno"
    if repetitions >= 15:
        return "Bueno"
    if repetitions >= 8:
        return "Regular"
    return "Bajo"


def _classify_sit_and_reach(value_cm, sex):
    normalized_sex = normalize_gender(sex)
    if value_cm is None or normalized_sex not in {"male", "female"}:
        return None
    if normalized_sex == "male":
        if value_cm >= 27:
            return "Excelente"
        if value_cm >= 17:
            return "Bueno"
        if value_cm >= 6:
            return "Promedio"
        if value_cm >= -2:
            return "Regular"
        return "Bajo"
    if value_cm >= 30:
        return "Excelente"
    if value_cm >= 21:
        return "Bueno"
    if value_cm >= 11:
        return "Promedio"
    if value_cm >= 1:
        return "Regular"
    return "Bajo"


def _build_karvonen_zones(resting_hr_bpm, heart_rate_reserve):
    if resting_hr_bpm is None or heart_rate_reserve is None:
        return {}
    boundary_values = [
        round(resting_hr_bpm + (heart_rate_reserve * pct))
        for pct in (0.5, 0.6, 0.7, 0.8, 0.9)
    ]
    return {
        "z1": {"label": "Suave", "low": boundary_values[0], "high": boundary_values[1]},
        "z2": {"label": "Moderado", "low": boundary_values[1], "high": boundary_values[2]},
        "z3": {"label": "Intenso", "low": boundary_values[2], "high": boundary_values[3]},
        "z4": {"label": "Máximo", "low": boundary_values[3], "high": boundary_values[4]},
    }


def _parse_numeric_payload(payload):
    parsed = {}
    specs = {
        "age_years": ("La edad", parse_int, {"minimum": 10, "maximum": 100, "required": False}),
        "weight_kg": ("El peso corporal", parse_float, {"minimum": 20, "maximum": 400, "required": False, "decimals": 2}),
        "height_cm": ("La talla", parse_float, {"minimum": 100, "maximum": 250, "required": False, "decimals": 1}),
        "waist_cm": ("La cintura", parse_float, {"minimum": 20, "maximum": 300, "required": False, "decimals": 1}),
        "hip_cm": ("La cadera", parse_float, {"minimum": 20, "maximum": 300, "required": False, "decimals": 1}),
        "chest_mm": ("El pliegue pectoral", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "triceps_mm": ("El pliegue tricipital", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "suprailiac_mm": ("El pliegue suprailiaco", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "abdominal_mm": ("El pliegue abdominal", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "subscapular_mm": ("El pliegue subescapular", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "midaxillary_mm": ("El pliegue axilar medio", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "thigh_mm": ("El pliegue de muslo medial", parse_float, {"minimum": 1, "maximum": 100, "required": False, "decimals": 1}),
        "resting_hr_bpm": ("La FC en reposo", parse_int, {"minimum": 20, "maximum": 220, "required": False}),
        "systolic_bp_mmhg": ("La tensión sistólica", parse_int, {"minimum": 60, "maximum": 260, "required": False}),
        "diastolic_bp_mmhg": ("La tensión diastólica", parse_int, {"minimum": 30, "maximum": 180, "required": False}),
        "push_ups_60_reps": ("Las push-ups en 60 segundos", parse_int, {"minimum": 0, "maximum": 300, "required": False}),
        "sit_and_reach_cm": ("El Sit and Reach", parse_float, {"minimum": -50, "maximum": 100, "required": False, "decimals": 1}),
        "cooper_km": ("El test de Cooper", parse_float, {"minimum": 0.1, "maximum": 10, "required": False, "decimals": 2}),
        "step_test_3min_hr": ("El Step Test 3 min", parse_int, {"minimum": 20, "maximum": 220, "required": False}),
        "handgrip_right_kg": ("El handgrip derecho", parse_float, {"minimum": 0, "maximum": 150, "required": False, "decimals": 1}),
        "handgrip_left_kg": ("El handgrip izquierdo", parse_float, {"minimum": 0, "maximum": 150, "required": False, "decimals": 1}),
        "single_leg_balance_s": ("El equilibrio monopodal", parse_float, {"minimum": 0, "maximum": 600, "required": False, "decimals": 1}),
        "y_balance_cm": ("El Y-Balance Test", parse_float, {"minimum": 0, "maximum": 300, "required": False, "decimals": 1}),
        "squat_5rm_kg": ("La sentadilla 5RM", parse_float, {"minimum": 0, "maximum": 500, "required": False, "decimals": 1}),
        "bench_press_5rm_kg": ("El press banca 5RM", parse_float, {"minimum": 0, "maximum": 500, "required": False, "decimals": 1}),
        "lat_pulldown_5rm_kg": ("El jalón supino 5RM", parse_float, {"minimum": 0, "maximum": 500, "required": False, "decimals": 1}),
        "shoulder_press_5rm_kg": ("El press hombro 5RM", parse_float, {"minimum": 0, "maximum": 300, "required": False, "decimals": 1}),
    }
    for key, (label, parser, options) in specs.items():
        parsed[key] = parser(payload.get(key), field_label=label, **options)
    return parsed


def _append_metric(results, metric_key, value, *, classification=None):
    if value is None or metric_key not in METRIC_DEFINITIONS:
        return
    config = METRIC_DEFINITIONS[metric_key]
    results.append(
        {
            "metric_key": metric_key,
            "metric_label": config["label"],
            "section_key": config["section"],
            "unit": config.get("unit") or "",
            "value_num": value if isinstance(value, (int, float)) else None,
            "value_text": None if isinstance(value, (int, float)) else str(value),
            "classification": classification,
            "display_order": config.get("order", 0),
            "is_derived": int(bool(config.get("derived"))),
        }
    )


def _hydrate_assessment(session_row, result_rows):
    if not session_row:
        return None
    assessment = dict(session_row)
    metrics = {}
    metric_details = {}
    grouped_results = {}
    for row in result_rows:
        item = dict(row)
        item["value"] = item["value_num"] if item["value_num"] is not None else item["value_text"]
        metrics[item["metric_key"]] = item["value"]
        metric_details[item["metric_key"]] = item
        grouped_results.setdefault(item["section_key"], []).append(item)
    for items in grouped_results.values():
        items.sort(key=lambda current: (current.get("display_order") or 0, current["metric_key"]))
    assessment["metrics"] = metrics
    assessment["metric_details"] = metric_details
    assessment["grouped_results"] = grouped_results
    assessment["sex_label"] = SEX_LABELS.get(assessment.get("sex"), "Sin especificar")
    return assessment


def _build_metric_results(metrics, classifications):
    metric_results = []
    for metric_key in (
        "weight_kg",
        "height_cm",
        "waist_cm",
        "hip_cm",
        "bmi",
        "fat_mass_kg",
        "lean_mass_kg",
        "bmr_mifflin",
    ):
        _append_metric(
            metric_results,
            metric_key,
            metrics.get(metric_key),
            classification=classifications.get(metric_key),
        )
    _append_metric(
        metric_results,
        "whr",
        metrics.get("whr"),
        classification=classifications.get("whr"),
    )
    _append_metric(
        metric_results,
        "whtr",
        metrics.get("whtr"),
        classification=classifications.get("whtr"),
    )
    for metric_key in (
        "chest_mm",
        "triceps_mm",
        "suprailiac_mm",
        "abdominal_mm",
        "subscapular_mm",
        "midaxillary_mm",
        "thigh_mm",
        "jp7_sum_mm",
        "body_fat_pct_jp7",
        "resting_hr_bpm",
        "hr_max_theoretical",
        "systolic_bp_mmhg",
        "diastolic_bp_mmhg",
        "heart_rate_reserve",
        "push_ups_60_reps",
        "sit_and_reach_cm",
        "cooper_km",
        "vo2max_cooper",
        "step_test_3min_hr",
        "handgrip_right_kg",
        "handgrip_left_kg",
        "single_leg_balance_s",
        "y_balance_cm",
        "squat_5rm_kg",
        "squat_1rm_est",
        "bench_press_5rm_kg",
        "bench_press_1rm_est",
        "lat_pulldown_5rm_kg",
        "lat_pulldown_1rm_est",
        "shoulder_press_5rm_kg",
        "shoulder_press_1rm_est",
    ):
        _append_metric(
            metric_results,
            metric_key,
            metrics.get(metric_key),
            classification=classifications.get(metric_key),
        )
    return metric_results


def _build_strength_snapshot(metrics):
    weight_kg = metrics.get("weight_kg")
    strength_fields = {
        "squat": ("squat_5rm_kg", "squat_1rm_est"),
        "bench_press": ("bench_press_5rm_kg", "bench_press_1rm_est"),
        "lat_pulldown": ("lat_pulldown_5rm_kg", "lat_pulldown_1rm_est"),
        "shoulder_press": ("shoulder_press_5rm_kg", "shoulder_press_1rm_est"),
    }
    snapshot = {}
    for label, (raw_key, one_rm_key) in strength_fields.items():
        one_rm = metrics.get(one_rm_key)
        ratio = None
        if one_rm is not None and weight_kg not in (None, 0):
            ratio = _safe_round(one_rm / weight_kg, 2)
        snapshot[label] = {
            "five_rm": metrics.get(raw_key),
            "one_rm": one_rm,
            "ratio_bodyweight": ratio,
        }
    return snapshot


def _prepare_assessment_payload(payload, physical_data=None, *, default_assessed_at=None):
    physical = safe_json_loads(physical_data, default={}) or {}
    assessed_at_raw = payload.get("assessed_at") or default_assessed_at
    assessed_at = parse_iso_date(
        assessed_at_raw,
        field_label="La fecha de valoración",
    )
    birth_date = _normalize_optional_date(
        payload.get("birth_date"),
        field_label="La fecha de nacimiento",
    )
    next_review_at = _normalize_optional_date(
        payload.get("next_review_at"),
        field_label="La fecha de próxima revisión",
    )
    sex = normalize_gender(payload.get("sex"))
    if sex is None and payload.get("sex"):
        sex = "other"

    objective_main = _normalize_optional_text(
        payload.get("objective_main"),
        field_label="El objetivo principal",
        max_length=240,
    )
    habitual_activity = _normalize_optional_text(
        payload.get("habitual_activity"),
        field_label="La actividad habitual",
        max_length=240,
    )
    pathologies = _normalize_optional_text(
        payload.get("pathologies"),
        field_label="Las patologías o lesiones",
        max_length=1200,
        multiline=True,
    )
    medications = _normalize_optional_text(
        payload.get("medications"),
        field_label="La medicación",
        max_length=1200,
        multiline=True,
    )
    notes = _normalize_optional_text(
        payload.get("notes"),
        field_label="Las notas",
        max_length=3000,
        multiline=True,
    )
    numeric = _parse_numeric_payload(payload)

    if numeric["height_cm"] is None and physical.get("height") is not None:
        try:
            numeric["height_cm"] = parse_float(
                physical.get("height"),
                field_label="La talla",
                minimum=100,
                maximum=250,
                required=False,
                decimals=1,
            )
        except ValidationError:
            numeric["height_cm"] = None
    if not sex:
        sex = normalize_gender(physical.get("gender"))
    if birth_date is None and physical.get("birth_date"):
        birth_date = _normalize_optional_date(
            physical.get("birth_date"),
            field_label="La fecha de nacimiento",
        )

    age_years = numeric["age_years"] or _calculate_age_years(birth_date, assessed_at)
    if age_years is None and physical.get("age") is not None:
        try:
            age_years = parse_int(
                physical.get("age"),
                field_label="La edad",
                minimum=10,
                maximum=100,
                required=False,
            )
        except ValidationError:
            age_years = None

    sum7_fields = [
        numeric["chest_mm"],
        numeric["triceps_mm"],
        numeric["suprailiac_mm"],
        numeric["abdominal_mm"],
        numeric["subscapular_mm"],
        numeric["midaxillary_mm"],
        numeric["thigh_mm"],
    ]
    jp7_sum_mm = _safe_round(sum(sum7_fields), 1) if all(value is not None for value in sum7_fields) else None
    body_fat_pct_jp7 = _calculate_body_fat_jp7(jp7_sum_mm, age_years, sex)
    bmi = calculate_bmi(numeric["weight_kg"], numeric["height_cm"])
    whr = calculate_whr(numeric["waist_cm"], numeric["hip_cm"])
    whr_risk = get_risk_assessment(whr, sex)
    whtr = calculate_whtr(numeric["waist_cm"], numeric["height_cm"])
    whtr_status = get_whtr_status(whtr)
    fat_mass_kg = (
        _safe_round((numeric["weight_kg"] * body_fat_pct_jp7 / 100), 2)
        if numeric["weight_kg"] is not None and body_fat_pct_jp7 is not None
        else None
    )
    lean_mass_kg = (
        _safe_round(numeric["weight_kg"] - fat_mass_kg, 2)
        if numeric["weight_kg"] is not None and fat_mass_kg is not None
        else None
    )
    bmr_mifflin = _calculate_bmr(numeric["weight_kg"], numeric["height_cm"], age_years, sex)
    hr_max_theoretical = (220 - age_years) if age_years is not None else None
    heart_rate_reserve = (
        hr_max_theoretical - numeric["resting_hr_bpm"]
        if hr_max_theoretical is not None and numeric["resting_hr_bpm"] is not None
        else None
    )
    vo2max_cooper = _calculate_vo2max_from_cooper(numeric["cooper_km"])
    squat_1rm_est = _estimate_one_rm(numeric["squat_5rm_kg"])
    bench_press_1rm_est = _estimate_one_rm(numeric["bench_press_5rm_kg"])
    lat_pulldown_1rm_est = _estimate_one_rm(numeric["lat_pulldown_5rm_kg"])
    shoulder_press_1rm_est = _estimate_one_rm(numeric["shoulder_press_5rm_kg"])

    metrics = dict(numeric)
    metrics.update(
        {
            "bmi": bmi,
            "fat_mass_kg": fat_mass_kg,
            "lean_mass_kg": lean_mass_kg,
            "bmr_mifflin": bmr_mifflin,
            "whr": whr,
            "whtr": whtr,
            "jp7_sum_mm": jp7_sum_mm,
            "body_fat_pct_jp7": body_fat_pct_jp7,
            "hr_max_theoretical": hr_max_theoretical,
            "heart_rate_reserve": heart_rate_reserve,
            "vo2max_cooper": vo2max_cooper,
            "squat_1rm_est": squat_1rm_est,
            "bench_press_1rm_est": bench_press_1rm_est,
            "lat_pulldown_1rm_est": lat_pulldown_1rm_est,
            "shoulder_press_1rm_est": shoulder_press_1rm_est,
        }
    )

    classifications = {
        "bmi": _classify_bmi(bmi),
        "whr": whr_risk,
        "whtr": whtr_status,
        "body_fat_pct_jp7": _classify_body_fat(body_fat_pct_jp7, sex),
        "resting_hr_bpm": _classify_resting_hr(numeric["resting_hr_bpm"]),
        "blood_pressure": _classify_blood_pressure(
            numeric["systolic_bp_mmhg"],
            numeric["diastolic_bp_mmhg"],
        ),
        "vo2max_cooper": _classify_vo2max(vo2max_cooper, age_years, sex),
        "push_ups_60_reps": _classify_push_ups(numeric["push_ups_60_reps"], sex),
        "sit_and_reach_cm": _classify_sit_and_reach(numeric["sit_and_reach_cm"], sex),
    }

    updated_physical = dict(physical)
    if numeric["height_cm"] is not None:
        updated_physical["height"] = numeric["height_cm"]
    if age_years is not None:
        updated_physical["age"] = age_years
    if sex:
        updated_physical["gender"] = SEX_LABELS.get(sex, sex)
    if birth_date:
        updated_physical["birth_date"] = birth_date

    return {
        "assessed_at": assessed_at,
        "birth_date": birth_date,
        "next_review_at": next_review_at,
        "sex": sex,
        "sex_label": SEX_LABELS.get(sex, "Sin especificar"),
        "age_years": age_years,
        "objective_main": objective_main,
        "habitual_activity": habitual_activity,
        "pathologies": pathologies,
        "medications": medications,
        "notes": notes,
        "numeric": numeric,
        "metrics": metrics,
        "classifications": classifications,
        "zones": _build_karvonen_zones(numeric["resting_hr_bpm"], heart_rate_reserve),
        "strength": _build_strength_snapshot(metrics),
        "metric_results": _build_metric_results(metrics, classifications),
        "updated_physical": updated_physical,
    }


def _fetch_assessment_results(assessment_ids):
    if not assessment_ids:
        return {}
    placeholders = ", ".join("?" for _ in assessment_ids)
    rows = fetch_all(
        f"""
        SELECT *
        FROM assessment_results
        WHERE assessment_id IN ({placeholders})
        ORDER BY display_order ASC, id ASC
        """,
        tuple(assessment_ids),
    )
    grouped = {}
    for row in rows:
        grouped.setdefault(row["assessment_id"], []).append(row)
    return grouped


def build_assessment_preview(payload, physical_data=None):
    try:
        prepared = _prepare_assessment_payload(
            payload or {},
            physical_data=physical_data,
            default_assessed_at=date.today().isoformat(),
        )
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))

    return ServiceResult.success(
        "Vista previa calculada.",
        data={
            "assessed_at": prepared["assessed_at"],
            "birth_date": prepared["birth_date"],
            "next_review_at": prepared["next_review_at"],
            "sex": prepared["sex"],
            "sex_label": prepared["sex_label"],
            "age_years": prepared["age_years"],
            "objective_main": prepared["objective_main"],
            "habitual_activity": prepared["habitual_activity"],
            "pathologies": prepared["pathologies"],
            "medications": prepared["medications"],
            "notes": prepared["notes"],
            "metrics": prepared["metrics"],
            "classifications": prepared["classifications"],
            "zones": prepared["zones"],
            "strength": prepared["strength"],
        },
    )


def save_assessment(coach_id, client_id, payload):
    if not has_coach_client_link(coach_id, client_id):
        return ServiceResult.failure("No tienes acceso a este cliente.")

    client = get_user_data(client_id)
    if not client:
        return ServiceResult.failure("No se ha encontrado el cliente.")

    coach = get_user_data(coach_id)
    if not coach:
        return ServiceResult.failure("No se ha encontrado el entrenador.")

    try:
        prepared = _prepare_assessment_payload(
            payload,
            physical_data=client.get("physical_data"),
        )
        assessment_number = parse_int(
            payload.get("assessment_number"),
            field_label="El número de valoración",
            minimum=1,
            required=False,
        )
    except ValidationError as exc:
        return ServiceResult.failure(str(exc))

    if assessment_number is None:
        row = fetch_one(
            "SELECT COALESCE(MAX(assessment_number), 0) AS max_number FROM assessment_sessions WHERE client_id = ?",
            (client_id,),
        )
        assessment_number = (row["max_number"] or 0) + 1

    metrics = prepared["metrics"]
    numeric = prepared["numeric"]
    metric_results = prepared["metric_results"]

    try:
        with db_session(write=True) as cursor:
            cursor.execute(
                """
                INSERT INTO assessment_sessions (
                    client_id,
                    coach_id,
                    assessment_number,
                    assessed_at,
                    birth_date,
                    sex,
                    age_years,
                    objective_main,
                    habitual_activity,
                    pathologies,
                    medications,
                    next_review_at,
                    notes,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (
                    client_id,
                    coach_id,
                    assessment_number,
                    prepared["assessed_at"],
                    prepared["birth_date"],
                    prepared["sex"],
                    prepared["age_years"],
                    prepared["objective_main"],
                    prepared["habitual_activity"],
                    prepared["pathologies"],
                    prepared["medications"],
                    prepared["next_review_at"],
                    prepared["notes"],
                ),
            )
            assessment_id = cursor.lastrowid

            cursor.executemany(
                """
                INSERT INTO assessment_results (
                    assessment_id,
                    metric_key,
                    metric_label,
                    section_key,
                    unit,
                    value_num,
                    value_text,
                    classification,
                    display_order,
                    is_derived
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        assessment_id,
                        item["metric_key"],
                        item["metric_label"],
                        item["section_key"],
                        item["unit"],
                        item["value_num"],
                        item["value_text"],
                        item["classification"],
                        item["display_order"],
                        item["is_derived"],
                    )
                    for item in metric_results
                ],
            )

            if any(
                value is not None
                for value in (
                    numeric["weight_kg"],
                    numeric["waist_cm"],
                    numeric["hip_cm"],
                    metrics["body_fat_pct_jp7"],
                )
            ):
                cursor.execute(
                    """
                    INSERT INTO measurements (client_id, weight, waist, hip, fat_pct, date)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        client_id,
                        numeric["weight_kg"],
                        numeric["waist_cm"],
                        numeric["hip_cm"],
                        metrics["body_fat_pct_jp7"],
                        prepared["assessed_at"],
                    ),
                )

            cursor.execute(
                "UPDATE users SET physical_data = ?, goal = COALESCE(?, goal) WHERE id = ?",
                (
                    json.dumps(prepared["updated_physical"], ensure_ascii=False),
                    prepared["objective_main"],
                    client_id,
                ),
            )
    except sqlite3.IntegrityError:
        return ServiceResult.failure("Ya existe una valoración con ese número para este cliente.")

    log_audit_event(
        "save_assessment",
        actor_user_id=coach_id,
        target_user_id=client_id,
        coach_id=coach_id,
        detail=f"Valoración #{assessment_number} registrada el {prepared['assessed_at']}.",
    )

    return ServiceResult.success(
        "Valoración guardada correctamente.",
        data={"assessment_id": assessment_id, "assessment_number": assessment_number},
    )


def get_assessment_history(client_id, coach_id=None, limit=12):
    if coach_id is not None and not has_coach_client_link(coach_id, client_id):
        return []

    params = [client_id]
    sql = """
        SELECT
            s.*,
            coach.full_name AS coach_name,
            client.full_name AS client_name
        FROM assessment_sessions s
        JOIN users coach ON coach.id = s.coach_id
        JOIN users client ON client.id = s.client_id
        WHERE s.client_id = ?
    """
    if coach_id is not None:
        sql += " AND s.coach_id = ?"
        params.append(coach_id)
    sql += " ORDER BY s.assessed_at DESC, s.id DESC LIMIT ?"
    params.append(limit)
    rows = fetch_all(sql, tuple(params))
    assessments = [dict(row) for row in rows]
    results_by_assessment = _fetch_assessment_results([item["id"] for item in assessments])
    return [_hydrate_assessment(item, results_by_assessment.get(item["id"], [])) for item in assessments]


def get_latest_assessment(client_id, coach_id=None):
    history = get_assessment_history(client_id, coach_id=coach_id, limit=1)
    return history[0] if history else None


def get_assessment_tracking_rows(client_id, coach_id=None, limit=12):
    rows = []
    for item in get_assessment_history(client_id, coach_id=coach_id, limit=limit):
        row = {
            "Fecha": item.get("assessed_at"),
            "Valoración": item.get("assessment_number"),
        }
        for metric_key, label in TRACKING_COLUMNS:
            row[label] = item["metrics"].get(metric_key)
        rows.append(row)
    return rows


def build_assessment_summary_markdown(coach_id, client_id, assessment_id=None):
    if not has_coach_client_link(coach_id, client_id):
        return ""

    assessment = None
    if assessment_id is None:
        assessment = get_latest_assessment(client_id, coach_id=coach_id)
    else:
        for item in get_assessment_history(client_id, coach_id=coach_id, limit=50):
            if item["id"] == assessment_id:
                assessment = item
                break
    if not assessment:
        return ""

    header_lines = [
        "# Valoración física",
        "",
        f"- Cliente: {assessment.get('client_name', 'N/D')}",
        f"- Entrenador: {assessment.get('coach_name', 'N/D')}",
        f"- Fecha: {_format_date(assessment.get('assessed_at'))}",
        f"- Nº valoración: {assessment.get('assessment_number') or 'N/D'}",
        f"- Sexo: {assessment.get('sex_label', 'Sin especificar')}",
        f"- Edad: {assessment.get('age_years') or 'N/D'} años",
        f"- Objetivo principal: {assessment.get('objective_main') or 'N/D'}",
        f"- Actividad habitual: {assessment.get('habitual_activity') or 'N/D'}",
        f"- Patologías/lesiones: {assessment.get('pathologies') or 'N/D'}",
        f"- Medicación: {assessment.get('medications') or 'N/D'}",
        f"- Próxima revisión: {_format_date(assessment.get('next_review_at'))}",
    ]
    if assessment.get("notes"):
        header_lines.extend(["", "## Observaciones", "", assessment["notes"]])

    body_lines = []
    for section_key in ("composition", "skinfolds", "cardio", "fitness", "strength"):
        items = assessment["grouped_results"].get(section_key) or []
        if not items:
            continue
        body_lines.extend(["", f"## {SECTION_LABELS.get(section_key, section_key.title())}", ""])
        for item in items:
            value_text = _format_value(item["value"], item.get("unit"))
            if item.get("classification"):
                value_text = f"{value_text} · {item['classification']}"
            body_lines.append(f"- {item['metric_label']}: {value_text}")

    return "\n".join(header_lines + body_lines).strip() + "\n"
