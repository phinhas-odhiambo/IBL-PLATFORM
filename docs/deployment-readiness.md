# IBL Platform deployment preparation

This document describes the supported deployment sequence for the existing
Django/GeoDjango API, Vite dashboard, and Expo mobile application. It contains
placeholders only; do not commit real credentials or provider-specific secrets.

## Backend

Build from `backend/` using `Dockerfile`. The image expects GDAL, GEOS, PROJ,
and PostgreSQL client libraries and runs the WSGI application
`config.wsgi:application` with Gunicorn on `${PORT:-10000}`. The container
currently runs `collectstatic` at build time and applies migrations at startup.
Review migration output and take a database backup before each production
release.

Required production variables include:

- `DJANGO_DEBUG=false`
- `DJANGO_SECRET_KEY` — a unique secret of at least 50 characters
- `DJANGO_ALLOWED_HOSTS` — comma-separated backend hostnames
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and
  `POSTGRES_PORT`
- `CORS_ALLOWED_ORIGINS` — exact HTTPS dashboard origins
- `CSRF_TRUSTED_ORIGINS` — exact HTTPS dashboard origins

Use a PostgreSQL database with PostGIS enabled. Apply migrations only to the
intended production database during the release procedure. The unauthenticated
health endpoint is `GET /api/health/` and returns a minimal service status.

## Dashboard

Configure the dashboard host with root directory `web/`, build command
`npm run build`, and output directory `dist`. Set `VITE_API_URL` to the public
HTTPS API base ending in `/api/v1`. Configure the static host to fall back to
`index.html` for client-side routes.

## Mobile

The Expo project identity, Android package ID, and signing configuration remain
unchanged. Configure the existing EAS environment with
`EXPO_PUBLIC_API_URL` set to the public HTTPS API base ending in `/api`,
`EXPO_PUBLIC_DATA_MODE=api`, and `EXPO_PUBLIC_DEMO_MODE=false`. Expo public
variables must never contain database credentials, signing secrets, or other
private values.

## Release verification

Before release, run backend checks and tests, the dashboard typecheck/tests/
build, and the mobile typecheck/API/bootstrap/application tests. After hosting
is configured, verify health, student registration, student login, profile
loading, faculty login, dashboard loading, attendance, document upload, and
logbook submission against the public HTTPS API.

## Rollback and service limits

Back up the managed database before migrations and retain the previous image and
frontend artifact for rollback. Confirm the provider's free-tier sleep,
ephemeral filesystem, request timeout, bandwidth, database storage, and build
quota limits. Uploaded media should use durable object storage before relying
on a container filesystem for production retention.

No provider service, repository, DNS record, EAS build, or deployment is created
by this audit.
