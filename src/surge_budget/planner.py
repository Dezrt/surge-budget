from __future__ import annotations

from surge_budget.models import (
    BudgetError,
    BudgetPlan,
    DeploymentBudget,
    QuotaSnapshot,
    Resources,
)


def build_plan(
    current: DeploymentBudget,
    candidate: DeploymentBudget,
    quota: QuotaSnapshot,
) -> BudgetPlan:
    _validate_identity(current, candidate, quota)

    current_allocation = current.pod_requests * current.replicas
    namespace_baseline = quota.used - current_allocation
    if (
        namespace_baseline.cpu_millicores < 0
        or namespace_baseline.memory_bytes < 0
    ):
        raise BudgetError(
            "quota.status.used меньше расчётных requests текущего Deployment; "
            "снимки, вероятно, сделаны в разное время"
        )

    # Начало: старые Pod ещё работают, поверх них создаётся первая surge-партия.
    early_phase = current_allocation + candidate.pod_requests * candidate.max_surge

    # Конец: новые Pod уже набраны, но до surge старых Pod ещё могут существовать.
    old_tail = min(current.replicas, candidate.max_surge)
    late_phase = (
        candidate.pod_requests * candidate.replicas
        + current.pod_requests * old_tail
    )
    steady_phase = candidate.pod_requests * candidate.replicas
    rollout_peak = early_phase.maximum(late_phase).maximum(steady_phase)
    namespace_peak = namespace_baseline + rollout_peak

    shortage = Resources(
        cpu_millicores=max(
            0,
            namespace_peak.cpu_millicores - quota.hard.cpu_millicores,
        ),
        memory_bytes=max(
            0,
            namespace_peak.memory_bytes - quota.hard.memory_bytes,
        ),
    )
    fits = shortage.cpu_millicores == 0 and shortage.memory_bytes == 0

    return BudgetPlan(
        deployment=current.name,
        namespace=current.namespace,
        current_replicas=current.replicas,
        candidate_replicas=candidate.replicas,
        max_surge=candidate.max_surge,
        current_pod=current.pod_requests,
        candidate_pod=candidate.pod_requests,
        quota_hard=quota.hard,
        quota_used=quota.used,
        namespace_baseline=namespace_baseline,
        rollout_peak=rollout_peak,
        namespace_peak=namespace_peak,
        shortage=shortage,
        fits=fits,
        warnings=current.warnings + candidate.warnings,
    )


def _validate_identity(
    current: DeploymentBudget,
    candidate: DeploymentBudget,
    quota: QuotaSnapshot,
) -> None:
    if (current.name, current.namespace) != (candidate.name, candidate.namespace):
        raise BudgetError(
            "current и candidate должны описывать один Deployment "
            "с одинаковыми metadata.name и metadata.namespace"
        )
    if quota.namespace != candidate.namespace:
        raise BudgetError(
            f"ResourceQuota относится к namespace {quota.namespace!r}, "
            f"а Deployment — к {candidate.namespace!r}"
        )

