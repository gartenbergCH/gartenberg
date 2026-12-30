#!/usr/bin/env python
import multiprocessing
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "gartenberg.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError:
        # The above import may fail for some other reason. Ensure that the
        # issue is really that Django is missing to avoid masking other
        # exceptions on Python 2.
        try:
            import django  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "Couldn't import Django. Are you sure it's installed and "
                "available on your PYTHONPATH environment variable? Did you "
                "forget to activate a virtual environment?"
            ) from exc
        raise
    if sys.argv[1:2] == ["test"]:
        # Seit Python 3.14 ist unter Linux "forkserver" Standard; `test --parallel` kann in Django 5.2 nur "fork" und
        # "spawn". Kann weg, sobald Django "forkserver" unterstützt (get_max_test_processes in django/test/runner.py).
        multiprocessing.set_start_method("fork")
    execute_from_command_line(sys.argv)
