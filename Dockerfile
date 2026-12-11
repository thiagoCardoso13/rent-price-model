FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-api.txt

COPY src ./src
COPY api ./api

# The data snapshot is taken when the image is built: from the open data by default, or synthetic
# files with --build-arg SOURCE=fixture (used by CI, which has no need of the real data).
ARG SOURCE=real
ENV PYTHONPATH=src
RUN if [ "$SOURCE" = "fixture" ]; then python -m rentmodel.fixture data/raw; \
    else python -m rentmodel.ingest; fi \
    && python -m rentmodel.clean \
    && rm -rf data/raw

EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
