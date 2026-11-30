#!/usr/bin/env python
"""Django management utility for CartIQ.

Usage (Windows, from project root):
    .venv\\Scripts\\python.exe manage.py <command>

Common commands:
    runserver          — start development server on http://127.0.0.1:8000/
    makemigrations     — generate migration files from model changes
    migrate            — apply migrations to the database
    createsuperuser    — create an admin user
    seed_demo          — load fictional demo data
    test               — run the test suite
    shell              — interactive Python shell with Django context
    check              — validate project configuration
"""
import os
import sys


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cartiq.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Activate the virtual environment:\n"
            "  Windows: .venv\\Scripts\\python.exe manage.py ...\n"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
