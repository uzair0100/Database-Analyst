-- SAFETY LAYER: the app runs generated SQL as analyst_ro, which may only read.
-- Even if the LLM writes DELETE or DROP, PostgreSQL itself refuses it.
-- Run with create_readonly_user.py, which fills in the password placeholder.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst_ro') THEN
        CREATE ROLE analyst_ro;
    END IF;
END
$$;

ALTER ROLE analyst_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {password};

-- By default everyone may create tables or temp tables. Take that away.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE olist FROM PUBLIC;

-- Allow connecting and reading, nothing else.
GRANT CONNECT ON DATABASE olist TO analyst_ro;
GRANT USAGE ON SCHEMA public TO analyst_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analyst_ro;
-- Tables created later by the admin user are readable too.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO analyst_ro;

-- Stop slow queries after 10 seconds. A session could change this setting,
-- so the app must also only allow SELECT statements (a later milestone).
ALTER ROLE analyst_ro SET statement_timeout = '10s';
