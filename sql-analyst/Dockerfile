FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python data/make_db.py
ENV PYTHONUNBUFFERED=1 PYDANTIC_AI_NO_BANNER=1
EXPOSE 8501
CMD ["./start.sh"]
