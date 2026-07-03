FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# /app/data holds project_monitor.db — mounted as a volume in
# docker-compose.yml so the database survives image rebuilds/redeploys.
RUN mkdir -p /app/data

EXPOSE 8077

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8077"]
