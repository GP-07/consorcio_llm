-- The role Grafana reads the database with: only the table of model calls, and only to read it.
-- Run it once, after "python manage.py migrate":
--   psql -d consorcio_llm -f observability/postgres/grafana_reader.sql
-- It has no password. If your PostgreSQL asks for one, set it and export GRAFANA_DATABASE_PASSWORD.
CREATE ROLE grafana_reader LOGIN;
ALTER ROLE grafana_reader SET default_transaction_read_only = on;
GRANT SELECT ON ai_llmcall TO grafana_reader;
