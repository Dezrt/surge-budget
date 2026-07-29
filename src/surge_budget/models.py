from __future__ import annotations

from dataclasses import asdict, dataclass


class BudgetError(ValueError):
    """Ошибка входных данных, из-за которой расчёту нельзя доверять."""


@dataclass(frozen=True)
class Resources:
    cpu_millicores: int = 0
    memory_bytes: int = 0

    def __add__(self, other: Resources) -> Resources:
        return Resources(
            cpu_millicores=self.cpu_millicores + other.cpu_millicores,
            memory_bytes=self.memory_bytes + other.memory_bytes,
        )

    def __sub__(self, other: Resources) -> Resources:
        return Resources(
            cpu_millicores=self.cpu_millicores - other.cpu_millicores,
            memory_bytes=self.memory_bytes - other.memory_bytes,
        )

    def __mul__(self, multiplier: int) -> Resources:
        return Resources(
            cpu_millicores=self.cpu_millicores * multiplier,
            memory_bytes=self.memory_bytes * multiplier,
        )

    def maximum(self, other: Resources) -> Resources:
        return Resources(
            cpu_millicores=max(self.cpu_millicores, other.cpu_millicores),
            memory_bytes=max(self.memory_bytes, other.memory_bytes),
        )


@dataclass(frozen=True)
class DeploymentBudget:
    name: str
    namespace: str
    replicas: int
    pod_requests: Resources
    max_surge: int = 0
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class QuotaSnapshot:
    name: str
    namespace: str
    hard: Resources
    used: Resources


@dataclass(frozen=True)
class BudgetPlan:
    deployment: str
    namespace: str
    current_replicas: int
    candidate_replicas: int
    max_surge: int
    current_pod: Resources
    candidate_pod: Resources
    quota_hard: Resources
    quota_used: Resources
    namespace_baseline: Resources
    rollout_peak: Resources
    namespace_peak: Resources
    shortage: Resources
    fits: bool
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

