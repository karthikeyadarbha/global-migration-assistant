#!/usr/bin/env bash
# Runs once, when the data volume is empty.
set -euo pipefail

: "${GMA_OWNER_PASSWORD:?GMA_OWNER_PASSWORD is not set}"
: "${GMA_APP_PASSWORD:?GMA_APP_PASSWORD is not set}"

# psql reads the passwords from the environment, so they never appear in argv.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv owner_password GMA_OWNER_PASSWORD
\getenv app_password GMA_APP_PASSWORD
\getenv db_name POSTGRES_DB

CREATE ROLE gma_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE gma_app LOGIN PASSWORD :'app_password';

ALTER DATABASE :"db_name" OWNER TO gma_owner;
ALTER SCHEMA public OWNER TO gma_owner;

-- PUBLIC can create temporary tables by default; remove that.
REVOKE ALL ON DATABASE :"db_name" FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db_name" TO gma_app;
GRANT USAGE ON SCHEMA public TO gma_app;

-- Data access to whatever gma_owner's migrations create later.
ALTER DEFAULT PRIVILEGES FOR ROLE gma_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gma_app;
ALTER DEFAULT PRIVILEGES FOR ROLE gma_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO gma_app;
SQL
