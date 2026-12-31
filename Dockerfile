FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY lottery_analyzer lottery_analyzer

# A pasta precisa existir com este dono para que o volume novo herde a permissão.
RUN useradd --system --uid 10001 lottery && install -d -o lottery /dados
USER lottery
VOLUME /dados
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --start-interval=1s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saude', timeout=4)"]

CMD ["python", "-m", "lottery_analyzer", "--host", "0.0.0.0", "--porta", "8000", "--dados", "/dados"]
