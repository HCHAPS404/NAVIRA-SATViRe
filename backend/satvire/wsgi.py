"""WSGI entrypoint para Gunicorn (sin flag --factory, compatible con versiones antiguas)."""

from satvire.app import create_app

app = create_app()
