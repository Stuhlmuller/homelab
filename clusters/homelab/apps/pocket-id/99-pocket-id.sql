BEGIN;

DO $$
DECLARE
  app_password text := btrim(pg_read_file('/run/pocket-id-secrets/app-password'), chr(10) || chr(13));
BEGIN
  IF app_password !~ '^[a-zA-Z0-9]{40}$' THEN
    RAISE EXCEPTION 'Pocket ID database credential does not match its contract';
  END IF;
  EXECUTE format('CREATE ROLE pocketid LOGIN PASSWORD %L', app_password);
END
$$;

REVOKE CONNECT ON DATABASE pocketid FROM PUBLIC;
ALTER DATABASE pocketid OWNER TO pocketid;
ALTER SCHEMA public OWNER TO pocketid;
COMMIT;
