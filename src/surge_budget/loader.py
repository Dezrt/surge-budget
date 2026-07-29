from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from surge_budget.models import (
    BudgetError,
    DeploymentBudget,
    QuotaSnapshot,
    Resources,
)
from surge_budget.quantities import parse_cpu, parse_memory, resolve_surge


def load_deployment(path: str | Path, *, candidate: bool) -> DeploymentBudget:
    raw = _load_one(path, kind="Deployment")
    metadata = _mapping(raw.get("metadata"), "metadata")
    spec = _mapping(raw.get("spec"), "spec")
    template = _mapping(spec.get("template"), "spec.template")
    pod_spec = _mapping(template.get("spec"), "spec.template.spec")

    name = _required_string(metadata, "name", "metadata")
    namespace = str(metadata.get("namespace", "default"))
    replicas = _non_negative_int(spec.get("replicas", 1), "spec.replicas")

    requests, warnings = _pod_requests(pod_spec)
    max_surge = 0
    if candidate:
        strategy = _mapping(spec.get("strategy", {}), "spec.strategy")
        strategy_type = strategy.get("type", "RollingUpdate")
        if strategy_type != "RollingUpdate":
            raise BudgetError(
                f"{path}: поддерживается только strategy.type=RollingUpdate"
            )
        rolling = _mapping(
            strategy.get("rollingUpdate", {}),
            "spec.strategy.rollingUpdate",
        )
        max_surge = resolve_surge(rolling.get("maxSurge", "25%"), replicas)

    return DeploymentBudget(
        name=name,
        namespace=namespace,
        replicas=replicas,
        pod_requests=requests,
        max_surge=max_surge,
        warnings=tuple(warnings),
    )


def load_quota(path: str | Path) -> QuotaSnapshot:
    raw = _load_one(path, kind="ResourceQuota")
    metadata = _mapping(raw.get("metadata"), "metadata")
    status = _mapping(raw.get("status"), "status")
    hard = _mapping(status.get("hard"), "status.hard")
    used = _mapping(status.get("used"), "status.used")

    return QuotaSnapshot(
        name=_required_string(metadata, "name", "metadata"),
        namespace=str(metadata.get("namespace", "default")),
        hard=_quota_resources(hard, "status.hard"),
        used=_quota_resources(used, "status.used"),
    )


def _load_one(path: str | Path, *, kind: str) -> dict[str, Any]:
    file_path = Path(path)
    try:
        with file_path.open(encoding="utf-8") as file:
            documents = [doc for doc in yaml.safe_load_all(file) if doc is not None]
    except FileNotFoundError as exc:
        raise BudgetError(f"файл не найден: {file_path}") from exc
    except yaml.YAMLError as exc:
        raise BudgetError(f"некорректный YAML в {file_path}: {exc}") from exc

    matches = [doc for doc in documents if isinstance(doc, dict) and doc.get("kind") == kind]
    if len(matches) != 1:
        raise BudgetError(
            f"{file_path}: ожидался ровно один объект kind={kind}, найдено {len(matches)}"
        )
    return matches[0]


def _pod_requests(pod_spec: dict[str, Any]) -> tuple[Resources, list[str]]:
    containers = pod_spec.get("containers")
    if not isinstance(containers, list) or not containers:
        raise BudgetError("spec.template.spec.containers должен быть непустым списком")

    warnings: list[str] = []
    regular = Resources()
    for index, container in enumerate(containers, start=1):
        request, missing = _container_requests(container, f"container #{index}")
        regular += request
        warnings.extend(missing)

    init_max = Resources()
    init_containers = pod_spec.get("initContainers", [])
    if not isinstance(init_containers, list):
        raise BudgetError("spec.template.spec.initContainers должен быть списком")
    for index, container in enumerate(init_containers, start=1):
        request, missing = _container_requests(container, f"initContainer #{index}")
        init_max = init_max.maximum(request)
        warnings.extend(missing)

    effective = regular.maximum(init_max)
    overhead = pod_spec.get("overhead", {})
    if overhead:
        overhead_map = _mapping(overhead, "spec.template.spec.overhead")
        effective += Resources(
            cpu_millicores=parse_cpu(
                overhead_map.get("cpu", "0"),
                context="pod overhead CPU",
            ),
            memory_bytes=parse_memory(
                overhead_map.get("memory", "0"),
                context="pod overhead memory",
            ),
        )
    return effective, warnings


def _container_requests(
    raw: object,
    context: str,
) -> tuple[Resources, list[str]]:
    container = _mapping(raw, context)
    name = str(container.get("name", context))
    resources = _mapping(container.get("resources", {}), f"{name}.resources")
    requests = _mapping(resources.get("requests", {}), f"{name}.resources.requests")
    limits = _mapping(resources.get("limits", {}), f"{name}.resources.limits")

    warnings: list[str] = []
    cpu = requests.get("cpu", limits.get("cpu"))
    memory = requests.get("memory", limits.get("memory"))
    if cpu is None:
        cpu = "0"
        warnings.append(f"{name}: CPU request не задан, в расчёте используется 0")
    if memory is None:
        memory = "0"
        warnings.append(f"{name}: memory request не задан, в расчёте используется 0")

    return (
        Resources(
            cpu_millicores=parse_cpu(cpu, context=f"{name} CPU request"),
            memory_bytes=parse_memory(memory, context=f"{name} memory request"),
        ),
        warnings,
    )


def _quota_resources(raw: dict[str, Any], context: str) -> Resources:
    cpu = raw.get("requests.cpu", raw.get("cpu"))
    memory = raw.get("requests.memory", raw.get("memory"))
    if cpu is None or memory is None:
        raise BudgetError(
            f"{context}: нужны ключи requests.cpu и requests.memory"
        )
    return Resources(
        cpu_millicores=parse_cpu(cpu, context=f"{context}.requests.cpu"),
        memory_bytes=parse_memory(memory, context=f"{context}.requests.memory"),
    )


def _mapping(value: object, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BudgetError(f"{context} должен быть объектом")
    return value


def _required_string(raw: dict[str, Any], key: str, context: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise BudgetError(f"{context}.{key} должен быть непустой строкой")
    return value.strip()


def _non_negative_int(value: object, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BudgetError(f"{context} должен быть целым неотрицательным числом")
    return value

