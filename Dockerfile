FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
RUN useradd -m crm
USER crm
EXPOSE 8000
CMD ["sh","-c","python -c 'from app import init; init()' && gunicorn -b 0.0.0.0:${PORT:-8000} app:app"]
