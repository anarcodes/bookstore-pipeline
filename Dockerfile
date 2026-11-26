FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Xarici asılılıq yoxdur: yalnız standart kitabxana (sqlite3, csv, unittest)
COPY pipeline ./pipeline
COPY sql ./sql
COPY tests ./tests
COPY data ./data
CMD ["sh", "-c", "python -m pipeline.run && python -m pipeline.run_queries"]
