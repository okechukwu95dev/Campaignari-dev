FROM python:3.12.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg=7:7.1.6-0+deb13u1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt && mkdir /data && chown 10001 /data
COPY features.json worker.py test_worker.py ./
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python","worker.py"]
