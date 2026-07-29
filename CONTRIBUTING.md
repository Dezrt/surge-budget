# Разработка

Локальная установка:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Проверки:

```bash
make test
make demo-safe
```

Изменение формулы должно сопровождаться тестом с конкретными значениями CPU,
памяти, реплик и `maxSurge`.

