FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt sqlalchemy>=2.0.0 psycopg2-binary>=2.9.0

COPY .streamlit /app/.streamlit
COPY data /app/data
COPY etl /app/etl
COPY sql /app/sql
COPY dashboard /app/dashboard
COPY logs /app/logs

EXPOSE 8501

CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
