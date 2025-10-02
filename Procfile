release: python manage.py migrate && python manage.py collectstatic --noinput
web: gunicorn vendor_connect_project.wsgi