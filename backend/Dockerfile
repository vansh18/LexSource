FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install --extra-index-url https://pypi.org/simple \
        --index-url https://download.pytorch.org/whl/cpu "torch==2.12.0+cpu" \
    && python -m pip install -r requirements.txt

COPY backend/ ./
COPY ["data/library_sources/The Digital Personal Data Protection Act, 2023.pdf", "/app/data/library_sources/"]
COPY ["data/library_sources/DPDP_Rules_2025_English_only.pdf", "/app/data/library_sources/"]
COPY ["data/library_sources/it_act_2000_updated.pdf", "/app/data/library_sources/"]
COPY evaluation/benchmark_40.json /app/evaluation/benchmark_40.json
COPY evaluation/refusal_10.json /app/evaluation/refusal_10.json

RUN mkdir -p /app/data/uploads /app/data/processed

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
