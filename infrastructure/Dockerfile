FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir "psycopg[binary,pool]==3.2.13" "cryptography==46.0.5" && python -c "import sqlite3;sqlite3.connect(':memory:').execute('CREATE VIRTUAL TABLE bounds USING rtree_i32(id,x,y)')"
RUN pip install --no-cache-dir redis==5.2.1
WORKDIR /app
RUN mkdir /store /operator && chown 10001:10001 /store /operator
COPY . .
USER 10001:10001
CMD ["python","-m","backend.service"]
