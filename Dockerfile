# One-shot job image: `docker run --rm --env-file .env <image>` scrapes, syncs once, exits 0/1.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/app/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY src ./src

RUN useradd --create-home appuser && mkdir -p /app/data && chown -R appuser /app/data
USER appuser

# ENTRYPOINT is python, CMD is the script: `docker run image`, `docker run image main.py`
# and `docker run image main.py` with -e API_KEY=... all run the job once.
ENTRYPOINT ["python"]
CMD ["main.py"]
