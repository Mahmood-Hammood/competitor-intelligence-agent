FROM python:3.12-slim

# Install GTK and WeasyPrint system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgobject-2.0-0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libcairo-gobject2 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# .tmp/ and brand/brand_config.json are gitignored but needed at runtime
RUN mkdir -p .tmp/.tmp/charts .tmp/scraped .tmp/reviews brand

# Secrets are injected at runtime via --env-file .env
# Never bake API keys into this image

CMD ["python", "tools/extract_brand.py"]
