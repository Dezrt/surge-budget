FROM python:3.12-slim-bookworm AS builder

WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels .

FROM python:3.12-slim-bookworm AS runtime

RUN groupadd --system surge-budget \
    && useradd --system --gid surge-budget --create-home surge-budget
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-cache-dir /wheels/*.whl \
    && rm -rf /wheels

USER surge-budget
WORKDIR /work
ENTRYPOINT ["surge-budget"]
CMD ["--help"]

