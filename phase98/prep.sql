CREATE TABLE IF NOT EXISTS prep_times(
  oid text PRIMARY KEY REFERENCES orders, outlet int NOT NULL REFERENCES outlets,
  portions int NOT NULL, started timestamptz NOT NULL DEFAULT clock_timestamp(),
  seconds int, minutes int NOT NULL, samples int NOT NULL);
CREATE INDEX IF NOT EXISTS recent_prep ON prep_times(outlet,portions,started DESC)
  WHERE seconds BETWEEN 60 AND 7200;

CREATE TABLE IF NOT EXISTS prep_jobs(
  outlet int NOT NULL,portions int NOT NULL,queued timestamptz DEFAULT clock_timestamp(),
  PRIMARY KEY(outlet,portions));
CREATE TABLE IF NOT EXISTS prep_model(
  outlet int NOT NULL,portions int NOT NULL,samples int NOT NULL,minutes int,
  PRIMARY KEY(outlet,portions));
-- Seed missing groups on upgrade, including any work from the synchronous edition.
INSERT INTO prep_jobs(outlet,portions)
  SELECT DISTINCT outlet,portions FROM prep_times WHERE seconds BETWEEN 60 AND 7200
  EXCEPT SELECT outlet,portions FROM prep_model ON CONFLICT DO NOTHING;

CREATE OR REPLACE FUNCTION kitchen_clock() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE kitchen int; size int; typical int; n int;
BEGIN
  IF OLD.stage='placed' AND NEW.stage='cooking' THEN
    SELECT d.outlet,s.qty INTO STRICT kitchen,size FROM destinations d
      JOIN sales s ON s.id=d.quote WHERE d.quote=NEW.id;
    SELECT samples,minutes INTO n,typical FROM prep_model WHERE outlet=kitchen AND portions=size;
    n=coalesce(n,0);
    INSERT INTO prep_times(oid,outlet,portions,minutes,samples)
      VALUES(NEW.id,kitchen,size,CASE WHEN n>=3 THEN typical ELSE 10+2*size END,n);
  ELSIF OLD.stage='cooking' AND NEW.stage='ready' THEN
    UPDATE prep_times SET seconds=floor(extract(epoch FROM clock_timestamp()-started))
      WHERE oid=NEW.id;
    INSERT INTO prep_jobs(outlet,portions)
      SELECT outlet,portions FROM prep_times WHERE oid=NEW.id AND seconds BETWEEN 60 AND 7200
      ON CONFLICT(outlet,portions) DO UPDATE SET queued=prep_jobs.queued;
  END IF;
  RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER kitchen_clock AFTER UPDATE OF stage ON orders
  FOR EACH ROW WHEN (OLD.stage IS DISTINCT FROM NEW.stage) EXECUTE FUNCTION kitchen_clock();
