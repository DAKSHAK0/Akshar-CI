FROM python:3.12-slim-bookworm
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/akshar
COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
RUN python -m pip install --no-cache-dir . \
    && python -m playwright install --with-deps chromium firefox webkit \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 akshar \
    && mkdir /work \
    && chown akshar:akshar /work
WORKDIR /work
USER akshar
ENTRYPOINT ["akshar"]
CMD ["--help"]
