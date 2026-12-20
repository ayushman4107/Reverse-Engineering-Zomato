CREATE TABLE preparation(
 sale TEXT PRIMARY KEY NOT NULL REFERENCES sales(id),
 portions INTEGER NOT NULL CHECK(portions>0),
 started_revision INTEGER NOT NULL CHECK(started_revision>0)
);
CREATE TRIGGER start_preparation AFTER UPDATE OF stage ON orders
 WHEN OLD.stage='placed' AND NEW.stage='cooking' BEGIN
 INSERT INTO preparation(sale,portions,started_revision)
 SELECT NEW.id,qty,NEW.rev FROM sales WHERE id=NEW.id;
END;
CREATE TRIGGER fixed_preparation BEFORE UPDATE ON preparation BEGIN
 SELECT RAISE(ABORT,'preparation records are immutable');
END;
CREATE TRIGGER keep_preparation BEFORE DELETE ON preparation BEGIN
 SELECT RAISE(ABORT,'preparation records are retained');
END;
PRAGMA user_version=6;
