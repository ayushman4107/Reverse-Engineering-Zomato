CREATE TABLE arrivals(
 oid TEXT NOT NULL REFERENCES orders(id),
 generation INTEGER NOT NULL,
 rider TEXT NOT NULL,
 revision INTEGER NOT NULL,
 PRIMARY KEY(oid,generation),
 UNIQUE(oid,revision)
);
CREATE TRIGGER require_arrival BEFORE UPDATE OF stage ON orders
 WHEN NEW.stage='en_route' AND OLD.stage!='en_route' AND
 (OLD.stage!='ready' OR NEW.rider IS NOT OLD.rider OR NEW.generation!=OLD.generation OR
 NOT EXISTS(SELECT 1 FROM arrivals a WHERE a.oid=OLD.id AND a.generation=OLD.generation AND a.rider=OLD.rider))
 BEGIN SELECT RAISE(ABORT,'arrival required'); END;
PRAGMA user_version=3;
