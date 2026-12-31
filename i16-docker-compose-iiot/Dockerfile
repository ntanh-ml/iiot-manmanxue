FROM python:3.12-slim
RUN pip install --no-cache-dir pymodbus==3.16.3 paho-mqtt==2.1.0
COPY app.py /app.py
ENV PYTHONUNBUFFERED=1
