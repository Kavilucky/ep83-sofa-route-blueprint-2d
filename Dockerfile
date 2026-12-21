FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir shapely==2.1.2 "psycopg[binary]==3.2.9"
COPY core.py bot.py service.py ./
USER 10001
CMD ["python", "service.py"]
