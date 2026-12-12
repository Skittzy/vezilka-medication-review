FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY backend/ backend/
COPY data/interactions/ data/interactions/
COPY demo-design/demo.sql demo-design/demo-presets.json demo-design/
COPY static/ static/
COPY templates/ templates/

RUN python -m data.interactions.import_data \
    && chmod 0444 data/interactions/interactions.sqlite

USER 10001:10001
RUN python -c "from backend.interactions import lookup; assert lookup('21212', '298869')['status'] == 'match'"

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
