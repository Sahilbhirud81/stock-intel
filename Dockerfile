# Optional. The normal way to run this project is the Windows virtual environment (see README).
# Tested on 2026-12-06 with Docker 28.5.2: image builds, app serves, commands and tests run.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
EXPOSE 8501
# The project folder is mounted at /app by docker-compose, so data stays in your Git folder.
CMD ["streamlit", "run", "app/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
