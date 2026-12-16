FROM docker.io/library/python:3.13-alpine
# time zones: Valheim writes local time to the log
RUN apk add --no-cache tzdata
COPY --chmod=0755 valheim-exporter.py /usr/local/bin/valheim-exporter.py
LABEL org.opencontainers.image.title="valheim-exporter" \
      org.opencontainers.image.description="Valheim server metrics for Prometheus from the console log, works with crossplay" \
      org.opencontainers.image.source="https://github.com/play4cake/grafana-dashboards-valheim-exporter" \
      org.opencontainers.image.licenses="MIT"
USER 65534:65534
EXPOSE 27001/tcp
ENTRYPOINT ["python3", "-u", "/usr/local/bin/valheim-exporter.py"]
