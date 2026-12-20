CREATE TABLE outlets(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL,
 x INTEGER NOT NULL, y INTEGER NOT NULL, radius INTEGER NOT NULL CHECK(radius>=0),
 opens INTEGER NOT NULL CHECK(opens BETWEEN 0 AND 1439),
 closes INTEGER NOT NULL CHECK(closes BETWEEN 0 AND 1439),
 enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
 available INTEGER NOT NULL CHECK(available>=0)
);
CREATE VIRTUAL TABLE bounds USING rtree_i32(id,x0,x1,y0,y1);
CREATE TRIGGER insert_bounds AFTER INSERT ON outlets BEGIN
 INSERT INTO bounds VALUES(NEW.id,NEW.x-NEW.radius,NEW.x+NEW.radius,NEW.y-NEW.radius,NEW.y+NEW.radius);
END;
CREATE TRIGGER move_bounds AFTER UPDATE OF x,y,radius ON outlets BEGIN
 UPDATE bounds SET x0=NEW.x-NEW.radius,x1=NEW.x+NEW.radius,y0=NEW.y-NEW.radius,y1=NEW.y+NEW.radius WHERE id=NEW.id;
END;
CREATE TRIGGER drop_bounds AFTER DELETE ON outlets BEGIN
 DELETE FROM bounds WHERE id=OLD.id;
END;
CREATE TABLE destinations(
 quote TEXT PRIMARY KEY REFERENCES quotes(id),
 outlet INTEGER NOT NULL REFERENCES outlets(id),
 x INTEGER NOT NULL,y INTEGER NOT NULL,checked INTEGER NOT NULL
);
CREATE TRIGGER sync_stock AFTER UPDATE OF stock ON menu WHEN NEW.id='bowl' BEGIN
 UPDATE outlets SET available=NEW.stock WHERE id=1;
END;
CREATE TRIGGER fixed_id BEFORE UPDATE OF id ON outlets BEGIN
 SELECT RAISE(ABORT,'outlet identifiers are fixed');
END;
PRAGMA user_version=5;
