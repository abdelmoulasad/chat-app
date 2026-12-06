# Image de base : Python 3.12 allegee
FROM python:3.12-slim

# Pas de fichiers .pyc, et logs affiches immediatement
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# On copie requirements.txt AVANT le code : Docker garde les dependances en cache
# et ne les reinstalle que si ce fichier change (build beaucoup plus rapide).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Securite : l'application ne tourne pas en root
RUN useradd --create-home appuser && chown -R appuser /code
USER appuser

EXPOSE 8000

# Verifie regulierement que l'application repond (route /health)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:' + os.environ.get('PORT', '8000') + '/health')"

# Render fournit le port dans la variable PORT (8000 par defaut en local).
# --proxy-headers : l'application voit qu'elle est derriere le proxy HTTPS de Render.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
