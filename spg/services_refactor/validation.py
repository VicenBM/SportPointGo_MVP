import re
import unicodedata
from datetime import date
from urllib.parse import urlparse


class ValidationError(ValueError):
    """Raised when domain input cannot be normalized safely."""


_SLUG_UNSAFE_RE = re.compile(r"[^a-z0-9]+")
_HEX_COLOR_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def clean_text(value, *, field_label, required=False, multiline=False, max_length=None):
    raw = "" if value is None else str(value)
    normalized = raw.strip() if multiline else " ".join(raw.strip().split())
    if not normalized:
        if required:
            raise ValidationError(f"{field_label} es obligatorio.")
        return None
    if max_length is not None and len(normalized) > max_length:
        raise ValidationError(f"{field_label} no puede superar {max_length} caracteres.")
    return normalized


def parse_slug(value, *, field_label, required=False, max_length=60):
    normalized = clean_text(value, field_label=field_label, required=required, max_length=240)
    if not normalized:
        return None
    ascii_text = unicodedata.normalize("NFKD", normalized).encode("ascii", "ignore").decode("ascii").lower()
    slug = _SLUG_UNSAFE_RE.sub("-", ascii_text).strip("-")
    slug = slug[:max_length].strip("-")
    if not slug:
        raise ValidationError(f"{field_label} no es válido.")
    return slug


def parse_hex_color(value, *, field_label, required=False):
    normalized = clean_text(value, field_label=field_label, required=required, max_length=20)
    if not normalized:
        return None
    if not _HEX_COLOR_RE.match(normalized):
        raise ValidationError(f"{field_label} debe ser un color hexadecimal válido.")
    normalized = normalized.lower()
    if not normalized.startswith("#"):
        normalized = f"#{normalized}"
    if len(normalized) == 4:
        normalized = "#" + "".join(char * 2 for char in normalized[1:])
    return normalized


def parse_choice(value, allowed, *, field_label, default=None):
    if value is None or str(value).strip() == "":
        if default is not None:
            return default
        raise ValidationError(f"{field_label} es obligatorio.")
    normalized = str(value).strip()
    if normalized not in allowed:
        raise ValidationError(f"{field_label} no es válido.")
    return normalized


def parse_iso_date(value, *, field_label, default=None):
    if value is None or str(value).strip() == "":
        if default is not None:
            value = default
        else:
            raise ValidationError(f"{field_label} es obligatoria.")
    if isinstance(value, date):
        return value.isoformat()
    try:
        return date.fromisoformat(str(value).strip()).isoformat()
    except ValueError as exc:
        raise ValidationError(f"{field_label} no es válida.") from exc


def parse_int(value, *, field_label, minimum=None, maximum=None, required=True):
    if value is None or str(value).strip() == "":
        if required:
            raise ValidationError(f"{field_label} es obligatorio.")
        return None
    try:
        normalized = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_label} debe ser un número entero.") from exc
    if minimum is not None and normalized < minimum:
        raise ValidationError(f"{field_label} debe ser igual o mayor que {minimum}.")
    if maximum is not None and normalized > maximum:
        raise ValidationError(f"{field_label} debe ser igual o menor que {maximum}.")
    return normalized


def parse_float(value, *, field_label, minimum=None, maximum=None, required=True, decimals=None):
    if value is None or str(value).strip() == "":
        if required:
            raise ValidationError(f"{field_label} es obligatorio.")
        return None
    try:
        normalized = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_label} debe ser un número.") from exc
    if minimum is not None and normalized < minimum:
        raise ValidationError(f"{field_label} debe ser igual o mayor que {minimum}.")
    if maximum is not None and normalized > maximum:
        raise ValidationError(f"{field_label} debe ser igual o menor que {maximum}.")
    if decimals is not None:
        normalized = round(normalized, decimals)
    return normalized


def parse_http_url(value, *, field_label, required=False):
    normalized = clean_text(value, field_label=field_label, required=required, max_length=500)
    if not normalized:
        return None
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValidationError(f"{field_label} debe ser una URL http(s) válida.")
    return normalized


def parse_profile_image(value, *, field_label):
    normalized = clean_text(value, field_label=field_label, required=False, max_length=2_500_000)
    if not normalized:
        return None
    if normalized.startswith("data:image/"):
        return normalized
    parsed = urlparse(normalized)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return normalized
    raise ValidationError(f"{field_label} no tiene un formato soportado.")


def ensure_json_object(value, *, field_label):
    if value is None:
        return None
    if not isinstance(value, (dict, list)):
        raise ValidationError(f"{field_label} tiene un formato no válido.")
    return value
