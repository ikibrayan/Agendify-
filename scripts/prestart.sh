#! /usr/bin/env bash

set -e
set -x

# Run migrations
alembic upgrade head

# Catálogos (habit_type, trigger): idempotente
python app/seed.py

# Create initial data in DB (superusuario)
python app/initial_data.py
