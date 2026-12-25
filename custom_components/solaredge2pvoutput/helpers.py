"""Unit conversion and status-label helpers."""
from __future__ import annotations

from .const import INVERTER_STATUS_LABELS


def to_watts(value: float, unit: str | None) -> float:
    u = (unit or "").strip().lower()
    if u == "kw":
        return value * 1_000
    if u == "mw":
        return value * 1_000_000
    return value


def to_watthours(value: float, unit: str | None) -> float:
    u = (unit or "").strip().lower()
    if u == "kwh":
        return value * 1_000
    if u == "mwh":
        return value * 1_000_000
    return value


def to_celsius(value: float, unit: str | None) -> float:
    u = (unit or "").strip().lower()
    if u in ("°f", "f"):
        return (value - 32) * 5 / 9
    return value


def status_label_from_state(raw_state: str) -> str:
    """Normalize a status entity's state to a readable label.

    Accepts either a numeric SunSpec status code (1-8) or an already
    human-readable text state (e.g. from a template sensor), as provided
    by the underlying integration (SolarEdge Modbus, SolarEdge cloud, ...).
    """
    stripped = raw_state.strip()
    try:
        code = float(stripped)  # some template/Modbus sensors report "4.0"
    except ValueError:
        return stripped
    return INVERTER_STATUS_LABELS.get(code, f"unknown ({stripped})")
