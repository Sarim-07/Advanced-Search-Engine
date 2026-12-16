FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m src.fetch_data
CMD ["sh", "-c", "uvicorn src.api:app_factory --factory --host 0.0.0.0 --port ${PORT:-8000}"]
