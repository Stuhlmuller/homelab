BEGIN;

DO $$
DECLARE
  app_password text := btrim(pg_read_file('/run/sure-secrets/app-password'), chr(10) || chr(13));
BEGIN
  IF app_password !~ '^[a-zA-Z0-9]{40}$' THEN
    RAISE EXCEPTION 'Sure database credential does not match its contract';
  END IF;
  EXECUTE format('CREATE ROLE sure LOGIN PASSWORD %L', app_password);
END
$$;

ALTER DATABASE sure OWNER TO sure;
ALTER SCHEMA public OWNER TO sure;
COMMIT;
