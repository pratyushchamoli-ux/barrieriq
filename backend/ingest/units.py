"""Unit normalization (architecture.md §4.5). ALL conversion happens here, at ingestion.

Policy: a value is converted ONLY by an exact, dimensional unit factor AND only if it was
measured at the canonical test condition. Anything else raises `NonStandardCondition` /
`ManualReviewRequired` so the value is held for manual review (see data/missing_values.md).
No rescaling for thickness, no RH/temperature correction, no per-package -> per-m2 conversion.
"""
from __future__ import annotations

from dataclasses import dataclass

# --- canonical reference conditions (§4.5) -------------------------------------------------
OTR_DRY = {"temp_c": 23.0, "rh_min": 50.0, "rh_max": 50.0}
OTR_WET = {"temp_c": 23.0, "rh_min": 85.0, "rh_max": 90.0}
WVTR_REF = {"temp_c": 38.0, "rh_min": 90.0, "rh_max": 90.0}
WVTR_ACCEPTED_TEMPS_C = (38.0, 40.0)  # ASTM F1249 / JIS Z 0208


class NonStandardCondition(ValueError):
    """Value measured at a non-canonical test condition: reject / hold for manual review."""


class ManualReviewRequired(ValueError):
    """Unit or basis cannot be converted safely (e.g. per-package rates)."""


@dataclass(frozen=True)
class Measurement:
    value: float
    unit: str
    temp_c: float | None = None
    rh_pct: float | None = None


# --- exact dimensional factors --------------------------------------------------------------
_IN2_PER_M2_OVER_100 = 15.5000310  # 1 m2 = 1550.0031 in2  => per-100in2 -> per-m2 factor
_OTR_UNITS = {
    "cm3/m2/day/atm": 1.0,
    "cc/m2/day/atm": 1.0,
    "cm3/(m2.day.atm)": 1.0,
    "cm3/m2/24h/atm": 1.0,
    # 1 atm is implied on ASTM D3985 / JIS K 7126 datasheets (e.g. Toray Barrialox)
    "cm3/m2/day": 1.0,
    "cc/m2/day": 1.0,
    "cm3/m2/24h": 1.0,
    "cc/m2/24h": 1.0,
    "ml/m2/24h": 1.0,
    "cm3/100in2/day/atm": _IN2_PER_M2_OVER_100,
    "cc/100in2/day/atm": _IN2_PER_M2_OVER_100,
    "cc/100in2/24h/atm": _IN2_PER_M2_OVER_100,
}
_WVTR_UNITS = {
    "g/m2/day": 1.0,
    "g/m2/24h": 1.0,
    "g/(m2.day)": 1.0,
    "g/100in2/day": _IN2_PER_M2_OVER_100,
    "g/100in2/24h": _IN2_PER_M2_OVER_100,
}
_THICKNESS_UM = {"um": 1.0, "micron": 1.0, "microns": 1.0, "mil": 25.4, "mm": 1000.0, "gauge": 0.254}
_FORCE_N = {"n": 1.0, "kgf": 9.80665, "lbf": 4.4482216152605, "gf": 0.00980665}
_PER_PACKAGE_HINTS = ("pkg", "package", "bottle", "carton", "container", "/pack")


def _norm(unit: str) -> str:
    return (unit.strip().lower().replace("·", ".").replace("³", "3").replace("²", "2")
            .replace("µ", "u").replace("μ", "u").replace(" ", "").replace("-", ""))


def _check_per_package(unit: str) -> None:
    if any(h in _norm(unit) for h in _PER_PACKAGE_HINTS):
        raise ManualReviewRequired(f"per-package rate '{unit}' is not interchangeable with per-m2 (§4.5)")


def _require_condition(m: Measurement, ref: dict, label: str) -> None:
    if m.temp_c is None or m.rh_pct is None:
        raise NonStandardCondition(f"{label}: test temperature and RH must be stated (got T={m.temp_c}, RH={m.rh_pct})")
    if abs(m.temp_c - ref["temp_c"]) > 0.5:
        raise NonStandardCondition(f"{label}: measured at {m.temp_c} C, canonical is {ref['temp_c']} C")
    if not (ref["rh_min"] - 1.0 <= m.rh_pct <= ref["rh_max"] + 1.0) and not (
            ref["rh_min"] <= m.rh_pct <= ref["rh_max"]):
        raise NonStandardCondition(
            f"{label}: measured at {m.rh_pct}% RH, canonical is {ref['rh_min']}-{ref['rh_max']}% RH")


def _convert(m: Measurement, table: dict, what: str) -> float:
    _check_per_package(m.unit)
    key = _norm(m.unit)
    norm_table = {_norm(k): v for k, v in table.items()}
    if key not in norm_table:
        raise ManualReviewRequired(f"unrecognised {what} unit '{m.unit}'")
    if m.value < 0:
        raise ValueError(f"{what} must be >= 0")
    return m.value * norm_table[key]


def normalize_otr_dry(m: Measurement) -> float:
    _require_condition(m, OTR_DRY, "otr_dry")
    return _convert(m, _OTR_UNITS, "OTR")


def normalize_otr_wet(m: Measurement) -> float:
    _require_condition(m, OTR_WET, "otr_wet")
    return _convert(m, _OTR_UNITS, "OTR")


def otr_dry_from_wet_fallback(m: Measurement) -> tuple[float, str]:
    """Use a measured 23 C / 85-90% RH OTR value as a conservative upper bound for otr_dry."""
    val = normalize_otr_wet(m)
    return val, f"wet-only conservative fallback ({m.temp_c:g}°C/{m.rh_pct:g}% RH)"


def normalize_wvtr(m: Measurement) -> float:
    """Accepts ASTM F1249 (38 C/90 % RH) and JIS Z 0208 (40 C/90 % RH). The exact condition
    MUST be recorded in the row's `source` note (see `wvtr_condition_note`)."""
    if m.temp_c is None or m.rh_pct is None:
        raise NonStandardCondition(f"wvtr: test temperature and RH must be stated (got T={m.temp_c}, RH={m.rh_pct})")
    if not any(abs(m.temp_c - t) <= 0.5 for t in WVTR_ACCEPTED_TEMPS_C):
        raise NonStandardCondition(
            f"wvtr: measured at {m.temp_c} C; accepted are {WVTR_ACCEPTED_TEMPS_C} C (ASTM 38 C / JIS 40 C)")
    if abs(m.rh_pct - 90.0) > 1.0:
        raise NonStandardCondition(f"wvtr: measured at {m.rh_pct}% RH, canonical is 90% RH")
    return _convert(m, _WVTR_UNITS, "WVTR")


def wvtr_condition_note(m: Measurement) -> str:
    std = "ASTM" if abs(m.temp_c - 38.0) <= 0.5 else "JIS Z 0208"
    return f"WVTR measured at {m.temp_c:g} C / {m.rh_pct:g}% RH ({std})"


def normalize_thickness_um(value: float, unit: str) -> float:
    key = _norm(unit)
    if key not in _THICKNESS_UM:
        raise ManualReviewRequired(f"unrecognised thickness unit '{unit}'")
    if value <= 0:
        raise ValueError("thickness must be > 0")
    return value * _THICKNESS_UM[key]


def normalize_temp_c(value: float, unit: str) -> float:
    k = _norm(unit)
    if k in ("c", "degc", "°c"):
        return value
    if k in ("f", "degf", "°f"):
        return (value - 32.0) * 5.0 / 9.0
    if k in ("k", "kelvin"):
        return value - 273.15
    raise ManualReviewRequired(f"unrecognised temperature unit '{unit}'")


def normalize_puncture_n(value: float, unit: str, method: str | None) -> float:
    """Puncture strength in N. A declared test method is mandatory (§4.5: one declared method)."""
    if not method:
        raise ManualReviewRequired("puncture strength requires a declared test method")
    key = _norm(unit)
    if key not in _FORCE_N:
        raise ManualReviewRequired(f"unrecognised force unit '{unit}'")
    return value * _FORCE_N[key]
