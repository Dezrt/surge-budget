"""Quota-aware strategy suggestions for stable, equal-size deployments."""
from dataclasses import dataclass

from surge_budget.models import BudgetError, DeploymentBudget, QuotaSnapshot, Resources
from surge_budget.planner import build_plan


@dataclass(frozen=True)
class Strategy:
    max_surge: int
    max_unavailable: int
    minimum_available: int
    peak: Resources


def advise(current: DeploymentBudget, candidate: DeploymentBudget,
           quota: QuotaSnapshot, minimum_available: int) -> list[Strategy]:
    """Rank by availability, then surge; assume terminated Pods release quota.

    Bound each resource independently over all mixtures of old/new Pods.
    This is not a scheduler simulation or a guarantee of rollout completion.
    """
    n = candidate.replicas
    if n != current.replicas or n < 1:
        raise BudgetError("advisor requires equal positive replica counts")
    if not 0 <= minimum_available <= n:
        raise BudgetError("minimum available must be between zero and replicas")
    if current.warnings or candidate.warnings:
        raise BudgetError("advisor requires explicit, reliable Pod requests")
    baseline = build_plan(current, candidate, quota).namespace_baseline
    old, new = current.pod_requests, candidate.pod_requests
    largest = old.maximum(new)
    smallest = Resources(min(old.cpu_millicores, new.cpu_millicores),
                         min(old.memory_bytes, new.memory_bytes))
    results = []
    for surge in range(n + 1):
        peak = baseline + largest * n + smallest * surge
        if peak.cpu_millicores > quota.hard.cpu_millicores or peak.memory_bytes > quota.hard.memory_bytes:
            continue
        unavailable = 0 if surge else 1
        if n - unavailable >= minimum_available:
            results.append(Strategy(surge, unavailable, n - unavailable, peak))
    return sorted(results, key=lambda s: (s.max_unavailable, -s.max_surge))
