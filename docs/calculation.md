# Модель расчёта

Surge Budget не пытается заменить Kubernetes scheduler. Он строит
консервативную оценку requests на уровне namespace.

## Requests одного Pod

Для обычных контейнеров requests складываются:

```text
pod_regular = app + sidecar + ...
```

Для init-контейнеров берётся наибольшее значение. Итоговый request Pod для
каждого ресурса:

```text
pod_request = max(sum(regular containers), max(init containers)) + overhead
```

CPU и память рассчитываются независимо.

## Базовая нагрузка

`ResourceQuota.status.used` уже содержит текущий Deployment, поэтому сначала
он исключается:

```text
baseline = quota_used - current_replicas * current_pod_request
```

Если получается отрицательное число, инструмент останавливается: вероятно,
Deployment и ResourceQuota были сняты в разное время.

## Пик RollingUpdate

Проверяются три состояния:

```text
early  = current_replicas * current_pod + maxSurge * candidate_pod
late   = candidate_replicas * candidate_pod + old_tail * current_pod
steady = candidate_replicas * candidate_pod
```

Где `old_tail` не превышает одновременно `maxSurge` и число старых реплик.

```text
rollout_peak  = max(early, late, steady)
namespace_peak = baseline + rollout_peak
```

Если `namespace_peak` превышает `quota.status.hard` по CPU или памяти, команда
возвращает код `2`.

