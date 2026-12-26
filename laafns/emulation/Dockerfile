# build context = laafns/ (see docker-compose.yml)
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 stress-ng \
    && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir paho-mqtt==2.1.0
WORKDIR /app
COPY emulation/fog_node.py emulation/scheduler_service.py emulation/entrypoint.sh /app/
COPY src/scheduler.py /app/scheduler.py
RUN chmod +x /app/entrypoint.sh
ENTRYPOINT ["/app/entrypoint.sh"]
