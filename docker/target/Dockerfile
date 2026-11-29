FROM python:3.11-slim

WORKDIR /srv/target
COPY server.py /srv/target/server.py

EXPOSE 8080 8443

CMD ["python3", "/srv/target/server.py"]
