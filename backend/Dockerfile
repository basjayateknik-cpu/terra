FROM python:3.12-slim
WORKDIR /app/backend
COPY requirements.lock.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home tera && mkdir -p private_uploads staticfiles && chown -R tera:tera /app
USER tera
CMD ["sh","-c","python manage.py migrate --noinput && python manage.py seed_demo --no-demo --password \"$SEED_PASSWORD\" && python manage.py collectstatic --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 330"]
