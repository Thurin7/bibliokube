# Étape 1 (builder) : installe les dépendances dans un environnement virtuel.
FROM python:3.13-slim AS builder
RUN python -m venv /venv
# requirements.txt est copié avant le code : tant qu'il ne change pas, Docker
# réutilise cette couche et n'installe pas tout à nouveau.
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# Étape 2 (image finale) : ne reprend que le résultat, sans les fichiers de l'étape 1.
FROM python:3.13-slim
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /srv
COPY --from=builder /venv /venv
COPY app ./app
# Utilisateur sans privilèges. Un numéro (et non un nom) permet à Kubernetes
# de vérifier la règle runAsNonRoot.
USER 10001
EXPOSE 8000
# --root-path : adresse publique du service derrière nginx, pour /api/reading/docs.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/api/reading"]
