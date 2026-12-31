FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml alembic.ini ./
COPY app app
COPY migrations migrations
# Editable, so the templates and drawings are read from the source folders.
RUN pip install --no-cache-dir -e .
RUN useradd --system --no-create-home gma
USER gma
