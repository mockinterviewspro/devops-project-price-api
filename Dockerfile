# ---- stage 1: build ----------------------------------------------------
# Install the dependencies into a virtual environment. pip and its caches
# stay in this stage and never reach the final image.
FROM python:3.13-slim AS build
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# ---- stage 2: run ------------------------------------------------------
FROM python:3.13-slim
# The commit SHA, passed in by CI, so /version shows which build is running.
ARG GIT_SHA=dev
ENV APP_VERSION=$GIT_SHA \
    PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /venv /venv
COPY app ./app
USER 10001
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app.main:app"]
