FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY src ./src
COPY alembic.ini ./
COPY migrations ./migrations
RUN pip install --no-cache-dir .
COPY studies ./studies
# Hash manifest only: the banks hold answer keys and are mounted at runtime (COUNT_DRIVEN_BANK_DIR).
COPY assessment/count_driven_banks.sha256 ./assessment/
EXPOSE 8000
CMD ["python", "-m", "solo_harness"]
