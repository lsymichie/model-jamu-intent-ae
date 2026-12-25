# For any host that runs a container (image not built or tested yet).
# Port 7860 and a non-root user with uid 1000 (what Hugging Face Spaces expected; harmless elsewhere).
FROM python:3.13-slim

RUN useradd -m -u 1000 user
WORKDIR /app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
USER user

# Secrets (INTERNAL_API_KEY, AI_API_KEY, ...) come from the host's settings, never from the image.
ENV PORT=7860 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
