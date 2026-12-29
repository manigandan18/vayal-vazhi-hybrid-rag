FROM python:3.12-slim

WORKDIR /app/backend

# Install packages first, so Docker can reuse this layer when only code changes
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt

COPY backend/ .
COPY data/processed/ /app/data/processed/
COPY evaluation/ /app/evaluation/

CMD ["python", "start.py"]
