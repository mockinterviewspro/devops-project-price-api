# ---- stage 1: build ----------------------------------------------------
# Install the dependencies into a virtual environment. pip and its caches
# stay in this stage and never reach the final image.
FROM python:3.13-slim AS build
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt
# pip is only needed to install. Remove it so the final image carries no
# installer (and none of the libraries pip bundles) for a scanner to flag.
RUN /venv/bin/python -m pip uninstall -y pip

# ---- stage 2: run ------------------------------------------------------
FROM python:3.13-slim
# The commit SHA, passed in by CI, so /version shows which build is running.
ARG GIT_SHA=dev
ENV APP_VERSION=$GIT_SHA \
    PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# The base image can lag behind Debian security fixes: install the ones that exist.
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
# The base image ships pip and its bundled wheels too: remove them, the app never installs anything at run time.
RUN python -m pip uninstall -y pip setuptools wheel || true; \
    rm -rf /usr/local/lib/python3.13/ensurepip/_bundled
RUN useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /venv /venv
COPY app ./app
USER 10001
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app.main:app"]
