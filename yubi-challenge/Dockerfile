FROM python:3.12.8-slim
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY src ./src
COPY config ./config
COPY sample_data ./sample_data
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["python", "-m", "voice_safety.demo"]
