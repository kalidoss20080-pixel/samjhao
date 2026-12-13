FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 tesseract-ocr tesseract-ocr-tam tesseract-ocr-hin tesseract-ocr-ori \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-render.txt .
RUN pip install --no-cache-dir -r requirements-render.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

ENV PORT=8000
ENV OCR_ENGINE=tesseract
ENV OMP_THREAD_LIMIT=1
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
