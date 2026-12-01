FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py db.py notebook_client.py question_bank.py ai_engine.py run.sh ./
COPY static/ ./static/

RUN chmod +x /app/run.sh

EXPOSE 8765
CMD ["/app/run.sh"]
