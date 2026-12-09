# Surge Budget

[![CI](https://github.com/Dezrt/surge-budget/actions/workflows/ci.yml/badge.svg)](https://github.com/Dezrt/surge-budget/actions/workflows/ci.yml)

Небольшой preflight-инструмент для Kubernetes. Перед RollingUpdate он считает,
сколько CPU и памяти понадобится в пиковый момент с учётом `maxSurge`, и
сравнивает оценку со снимком `ResourceQuota`.

## Зачем я это сделал

При превышении ResourceQuota API Server отклоняет создание Pod (FailedCreate).
Если Pod создан, но не помещается на Node, возможен Pending (FailedScheduling). Особенно легко пропустить
проблему, когда одновременно меняются:

- requests контейнера;
- число реплик;
- процент `maxSurge`;
- занятое место в namespace.

Surge Budget показывает расчёт до применения манифеста. Он не обращается к
кластеру и ничего в нём не меняет: входом служат три YAML-файла, поэтому
проверку удобно запускать в pull request или локально.

## Пример

```bash
surge-budget \
  --current examples/current-deployment.yaml \
  --candidate examples/candidate-deployment.yaml \
  --quota examples/quota-tight.yaml
```

Результат:

```text
ПРОВЕРКА РЕСУРСОВ: РЕЛИЗ ЗАБЛОКИРОВАН

Deployment: shop/checkout
Реплики: 6 -> 6
maxSurge: 2 дополнительных Pod

Requests одного Pod:
  текущий:   CPU 300m, memory 320 MiB
  кандидат:  CPU 450m, memory 448 MiB

Пиковая оценка namespace:
  CPU:    5.5 cores / 5 cores
  Memory: 4.38 GiB / 5 GiB

Причина блокировки:
  не хватает 500m CPU
```

Коды завершения:

| Код | Значение |
|---:|---|
| `0` | Для RollingUpdate хватает CPU и памяти |
| `1` | Входные данные некорректны, расчёту нельзя доверять |
| `2` | Пиковая оценка превышает ResourceQuota |

## Быстрый запуск

Требуется Python 3.11 или новее.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .

make test
make demo-safe
```

`make demo` намеренно заканчивается кодом `2`: тесная квота не вмещает релиз.

## Как получить входные файлы

Текущее состояние и квоту можно снять из кластера:

```bash
kubectl get deployment checkout -n shop -o yaml > current.yaml
kubectl get resourcequota shop-budget -n shop -o yaml > quota.yaml
```

Кандидат обычно получается после рендера Helm chart:

```bash
helm template checkout ./charts/checkout \
  --namespace shop \
  --set image.tag=1.8.0 > candidate.yaml
```

После этого:

```bash
surge-budget \
  --current current.yaml \
  --candidate candidate.yaml \
  --quota quota.yaml
```

## Что именно учитывается

- сумма requests всех обычных контейнеров, включая sidecar;
- наибольший request среди init-контейнеров;
- Pod overhead;
- CPU в cores и millicores;
- память в `Ki`, `Mi`, `Gi`, а также десятичных единицах;
- абсолютный или процентный `maxSurge`;
- текущие `status.used` и `status.hard` у ResourceQuota;
- изменение requests и числа реплик между версиями.

Если request не указан, Kubernetes может использовать limit или значение из
LimitRange. Surge Budget использует limit как request, когда он задан, иначе
считает request нулевым и выводит предупреждение.

## Модель расчёта

Из `quota.status.used` вычитаются requests текущего Deployment. Так получается
базовая нагрузка остальных объектов namespace.

Затем оцениваются три состояния:

1. старые Pod плюс первая surge-партия кандидата;
2. все новые Pod плюс хвост старых Pod;
3. стабильное состояние после завершения обновления.

Для CPU и памяти берётся максимальное значение из этих состояний, после чего к
нему возвращается базовая нагрузка namespace.

Подробнее: [docs/calculation.md](docs/calculation.md).

## Ограничения версии 0.1

- поддерживается только `Deployment` со стратегией `RollingUpdate`;
- требуется ResourceQuota с `status.hard` и `status.used`;
- не моделируются node affinity, taints, topology spread и свободное место
  отдельных Node;
- не учитывается динамическое изменение реплик через HPA во время расчёта;
- restartable init containers пока считаются как обычные init containers.

Это намеренные границы: инструмент отвечает только на один вопрос — достаточно
ли namespace-бюджета requests для проведения RollingUpdate.

## Rollout Strategy Advisor (experimental)

```bash
surge-budget --current examples/current-deployment.yaml --candidate examples/candidate-deployment.yaml --quota examples/quota-tight.yaml --min-available 5
```

Advisor ranks absolute surge values from 0 to replicas by availability, then surge.
For the tight example it suggests maxSurge=0, maxUnavailable=1 (4900m CPU).
With --min-available 6 it returns exit code 2: no strategy fits this conservative model.
Exit 0 in advisor mode means a suggestion exists, not that the original candidate fits.
JSON output contains a strategies array. No manifests or cluster objects are modified.

The bound assumes equal positive replica counts, stable background usage, explicit
requests and no extra terminating Pods. It is not a scheduling or readiness simulation.
A rejected strategy may still work in practice; a suggested strategy may fail due to
admission, termination delays, scheduling, or application health. Review before applying.
