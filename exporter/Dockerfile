FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && useradd --system --no-create-home --uid 10001 appuser
COPY app.py .
USER appuser
EXPOSE 8000
CMD ["python", "-u", "app.py"]