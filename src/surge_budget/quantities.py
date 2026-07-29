from __future__ import annotations

import re
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from surge_budget.models import BudgetError

_MEMORY_FACTORS = {
    "": 1,
    "k": 1_000,
    "K": 1_000,
    "M": 1_000_000,
    "G": 1_000_000_000,
    "T": 1_000_000_000_000,
    "Ki": 1 << 10,
    "Mi": 1 << 20,
    "Gi": 1 << 30,
    "Ti": 1 << 40,
}
_MEMORY_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)([kKMGT]|Ki|Mi|Gi|Ti)?$")
_CPU_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(m)?$")


def parse_cpu(value: object, *, context: str) -> int:
    text = str(value).strip()
    match = _CPU_RE.fullmatch(text)
    if match is None:
        raise BudgetError(f"{context}: некорректное значение CPU {text!r}")
    amount, suffix = match.groups()
    try:
        millicores = (
            Decimal(amount)
            if suffix == "m"
            else Decimal(amount) * Decimal(1000)
        )
    except (InvalidOperation, ValueError) as exc:
        raise BudgetError(f"{context}: некорректное значение CPU {text!r}") from exc

    if millicores < 0 or millicores != millicores.to_integral_value():
        raise BudgetError(
            f"{context}: CPU должен быть неотрицательным и иметь точность не меньше 1m"
        )
    return int(millicores)


def parse_memory(value: object, *, context: str) -> int:
    text = str(value).strip()
    match = _MEMORY_RE.fullmatch(text)
    if match is None:
        raise BudgetError(f"{context}: некорректное значение памяти {text!r}")

    amount, suffix = match.groups()
    result = Decimal(amount) * _MEMORY_FACTORS[suffix or ""]
    if result < 0 or result != result.to_integral_value():
        raise BudgetError(f"{context}: память должна задавать целое число байт")
    return int(result)


def resolve_surge(value: object, replicas: int) -> int:
    if isinstance(value, bool):
        raise BudgetError("maxSurge не может быть boolean")
    if isinstance(value, int):
        if value < 0:
            raise BudgetError("maxSurge не может быть отрицательным")
        return value

    text = str(value).strip()
    if text.endswith("%"):
        try:
            percent = Decimal(text[:-1])
        except InvalidOperation as exc:
            raise BudgetError(f"некорректный maxSurge {text!r}") from exc
        if percent < 0:
            raise BudgetError("maxSurge не может быть отрицательным")
        surge = Decimal(replicas) * percent / Decimal(100)
        return int(surge.to_integral_value(rounding=ROUND_CEILING))

    try:
        absolute = int(text)
    except ValueError as exc:
        raise BudgetError(f"некорректный maxSurge {text!r}") from exc
    if absolute < 0:
        raise BudgetError("maxSurge не может быть отрицательным")
    return absolute


def format_cpu(value: int) -> str:
    if value >= 1000:
        cores = f"{value / 1000:.3f}".rstrip("0").rstrip(".")
        return f"{cores} cores"
    return f"{value}m"


def format_memory(value: int) -> str:
    gib = 1 << 30
    mib = 1 << 20
    if value >= gib:
        amount = f"{value / gib:.2f}".rstrip("0").rstrip(".")
        return f"{amount} GiB"
    return f"{value / mib:.1f}".rstrip("0").rstrip(".") + " MiB"
