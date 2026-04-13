FROM python:3.10-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir -r requirements.txt
RUN python app/database.py

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app.app:app"]
