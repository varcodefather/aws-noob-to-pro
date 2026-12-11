FROM python:3.13-alpine
WORKDIR /app
RUN pip install --no-cache-dir psycopg[binary]==3.2.10
COPY app.py .
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py", "serve"]
