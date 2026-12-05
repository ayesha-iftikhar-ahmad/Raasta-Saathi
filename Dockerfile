# Raasta Saathi — Koyeb (free, no card) Dockerfile
# Python stdlib only: no dependencies to install.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py index.html ./
ENV GATEWAY_MODE=simulated
ENV SMS_SYSTEM_NUMBER=7246
EXPOSE 8000
CMD ["python3", "app.py", "--host", "0.0.0.0"]
