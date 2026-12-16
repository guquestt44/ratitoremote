FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server ./server
COPY web ./web
# Render fornece a porta em PORT (normalmente 10000).
EXPOSE 10000
# Usa a porta informada pela plataforma e mantém 10000 como fallback local.
CMD ["sh", "-c", "exec uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
