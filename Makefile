.PHONY: init start_uwsgi start_dev start test pip_freeze

# Set up the production system by collecting static files and applying migrations
init:
	python manage.py collectstatic --noinput
	python manage.py migrate --noinput

# Start the application using the high-performance uWSGI production web server
start_uwsgi:
	uwsgi --ini docker/uwsgi.ini

# Start the local Django development server (restricted from production usage)
start_dev:
	python manage.py runserver 0.0.0.0:8000

# Initialize system settings and immediately boot up the production uWSGI server
start: init start_uwsgi

# Execute the project automated test suite via pytest
test:
	pytest

# Freeze installed python dependencies accurately into the production requirements file
pip_freeze:
	pip freeze > pip/requirements.prod.txt
	@echo "Successfully frozen current dependencies into pip/requirements.prod.txt"