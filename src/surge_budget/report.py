from __future__ import annotations

import json

from surge_budget.models import BudgetPlan, Resources
from surge_budget.quantities import format_cpu, format_memory


def render_text(plan: BudgetPlan) -> str:
    heading = "РЕЛИЗ ПОМЕЩАЕТСЯ" if plan.fits else "РЕЛИЗ ЗАБЛОКИРОВАН"
    lines = [
        f"ПРОВЕРКА РЕСУРСОВ: {heading}",
        "",
        f"Deployment: {plan.namespace}/{plan.deployment}",
        f"Реплики: {plan.current_replicas} -> {plan.candidate_replicas}",
        f"maxSurge: {plan.max_surge} дополнительных Pod",
        "",
        "Requests одного Pod:",
        f"  текущий:   {_format_resources(plan.current_pod)}",
        f"  кандидат:  {_format_resources(plan.candidate_pod)}",
        "",
        "Пиковая оценка namespace:",
        (
            f"  CPU:    {format_cpu(plan.namespace_peak.cpu_millicores)} / "
            f"{format_cpu(plan.quota_hard.cpu_millicores)}"
        ),
        (
            f"  Memory: {format_memory(plan.namespace_peak.memory_bytes)} / "
            f"{format_memory(plan.quota_hard.memory_bytes)}"
        ),
        "",
    ]

    if plan.fits:
        cpu_free = plan.quota_hard.cpu_millicores - plan.namespace_peak.cpu_millicores
        memory_free = plan.quota_hard.memory_bytes - plan.namespace_peak.memory_bytes
        lines.extend(
            [
                "После учёта surge запас остаётся:",
                f"  CPU:    {format_cpu(cpu_free)}",
                f"  Memory: {format_memory(memory_free)}",
            ]
        )
    else:
        lines.append("Причина блокировки:")
        if plan.shortage.cpu_millicores:
            lines.append(
                f"  не хватает {format_cpu(plan.shortage.cpu_millicores)} CPU"
            )
        if plan.shortage.memory_bytes:
            lines.append(
                f"  не хватает {format_memory(plan.shortage.memory_bytes)} memory"
            )
        lines.append("Уменьшите maxSurge, requests или освободите ресурсы в namespace.")

    if plan.warnings:
        lines.extend(["", "Предупреждения:"])
        lines.extend(f"  - {warning}" for warning in plan.warnings)
    return "\n".join(lines)


def render_json(plan: BudgetPlan) -> str:
    return json.dumps(plan.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)


def _format_resources(resources: Resources) -> str:
    return (
        f"CPU {format_cpu(resources.cpu_millicores)}, "
        f"memory {format_memory(resources.memory_bytes)}"
    )

