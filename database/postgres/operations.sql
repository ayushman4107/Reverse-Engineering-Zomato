-- Preserve who completed a delivery before the order releases the rider.
CREATE TABLE IF NOT EXISTS delivery_log(
    oid text PRIMARY KEY REFERENCES orders(id),
    outlet int NOT NULL REFERENCES outlets(id), rider text NOT NULL,
    finished timestamptz NOT NULL DEFAULT clock_timestamp(),
    food int NOT NULL, portions int NOT NULL);
CREATE INDEX IF NOT EXISTS feed_recent ON delivery_log(finished DESC,oid DESC);
CREATE INDEX IF NOT EXISTS by_kitchen ON delivery_log(outlet,finished DESC);
CREATE INDEX IF NOT EXISTS by_partner ON delivery_log(rider,finished DESC);
CREATE OR REPLACE FUNCTION record_delivery() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO delivery_log(oid,outlet,rider,food,portions)
    SELECT NEW.id,d.outlet,OLD.rider,(q.snapshot::json->>'subtotal')::integer,s.qty
    FROM destinations d JOIN sales s ON s.id=d.quote JOIN quotes q ON q.id=s.id
    WHERE d.quote=NEW.id;
    RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER record_delivery AFTER UPDATE OF stage ON orders
    FOR EACH ROW WHEN (OLD.stage='en_route' AND NEW.stage='delivered') EXECUTE FUNCTION record_delivery();
ALTER TABLE prep_times ADD COLUMN IF NOT EXISTS manual boolean NOT NULL DEFAULT false;
