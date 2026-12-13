FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY tracker.py .
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001
CMD ["python", "-u", "tracker.py"]

FROM base AS test
COPY test_tracker.py .
CMD ["python", "-m", "unittest", "-v"]

FROM base AS runtime
