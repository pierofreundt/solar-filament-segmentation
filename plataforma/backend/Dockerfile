# Backend de Filum: API FastAPI y U-Net en PyTorch para CPU.
# Se construye desde la raíz del repositorio con docker compose (ver docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/srv/src:/srv/plataforma/backend

WORKDIR /srv

# PyTorch solo para CPU: unos 200 MB, frente a varios GB de la versión con CUDA
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
COPY plataforma/backend/requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

# Código, pesos del modelo y métricas de evaluación. Los datos de MAGFiLO se montan como volumen.
COPY src/ src/
COPY plataforma/backend/app/ plataforma/backend/app/
COPY modelos/unet_filamentos.pt modelos/unet_filamentos.json modelos/
COPY resultados/etapa_2_unet/ resultados/etapa_2_unet/

# Usuario sin privilegios; solo puede escribir en el almacén
RUN useradd --create-home --uid 1000 filum \
 && mkdir -p plataforma/almacen \
 && chown -R filum:filum plataforma/almacen
USER filum

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud', timeout=4)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
