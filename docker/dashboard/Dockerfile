FROM python:3.11-slim

RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0 pydantic==2.10.6

WORKDIR /app
CMD ["python3", "/app/docker/dashboard/run_dashboard.py"]
