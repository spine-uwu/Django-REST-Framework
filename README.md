# Django REST Framework and CI automation project

A simple REST API built with Django REST Framework.

## Tech Stack

- Python 3.12
- Django
- Django REST Framework
- SQLite
- uv
- GitHub Actions

## Installation

```bash
uv sync
```

## Database Migration

```bash
uv run python manage.py migrate
```

## Run Server

```bash
uv run python manage.py runserver
```

## Run Tests

```bash
uv run python manage.py test
```

## CI/CD

GitHub Actions automatically runs Django checks, migrations, and tests on pushes and pull requests.

