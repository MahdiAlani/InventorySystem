FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

# Install fonts
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        fonts-dejavu \
        fonts-liberation \
        fontconfig && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
