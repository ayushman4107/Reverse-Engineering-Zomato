CREATE TABLE dishes(
 outlet INTEGER NOT NULL REFERENCES outlets(id),
 sku TEXT NOT NULL,
 label TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price>0),
 stock INTEGER NOT NULL CHECK(stock>=0),
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 version INTEGER NOT NULL DEFAULT 1,
 PRIMARY KEY(outlet,sku)
);
CREATE TABLE sale_lines(
 sale TEXT NOT NULL REFERENCES sales(id),outlet INTEGER NOT NULL,
 sku TEXT NOT NULL,qty INTEGER NOT NULL CHECK(qty>0),
 unit INTEGER NOT NULL CHECK(unit>0),
 PRIMARY KEY(sale,sku),
 FOREIGN KEY(outlet,sku) REFERENCES dishes(outlet,sku)
);
CREATE TRIGGER same_kitchen BEFORE INSERT ON sale_lines
 WHEN NOT EXISTS(SELECT 1 FROM destinations WHERE quote=NEW.sale AND outlet=NEW.outlet)
 BEGIN SELECT RAISE(ABORT,'kitchen mismatch'); END;
CREATE TRIGGER fixed_item BEFORE UPDATE OF outlet,sku ON dishes
 BEGIN SELECT RAISE(ABORT,'item key is fixed'); END;
CREATE TRIGGER fixed_line BEFORE UPDATE ON sale_lines
 BEGIN SELECT RAISE(ABORT,'fixed purchase'); END;
CREATE TRIGGER keep_line BEFORE DELETE ON sale_lines
 BEGIN SELECT RAISE(ABORT,'retain purchase'); END;
CREATE TRIGGER menu_insert AFTER INSERT ON dishes BEGIN
 UPDATE outlets SET available=coalesce((SELECT sum(stock) FROM dishes WHERE outlet=NEW.outlet AND active=1),0)
 WHERE id=NEW.outlet;
END;
CREATE TRIGGER menu_stock AFTER UPDATE OF stock,active ON dishes BEGIN
 UPDATE outlets SET available=coalesce((SELECT sum(stock) FROM dishes WHERE outlet=NEW.outlet AND active=1),0)
 WHERE id=NEW.outlet;
END;
CREATE TRIGGER menu_delete AFTER DELETE ON dishes BEGIN
 UPDATE outlets SET available=coalesce((SELECT sum(stock) FROM dishes WHERE outlet=OLD.outlet AND active=1),0)
 WHERE id=OLD.outlet;
END;
CREATE TRIGGER price_version AFTER UPDATE OF price,label,active ON dishes BEGIN
 UPDATE dishes SET version=OLD.version+1 WHERE outlet=NEW.outlet AND sku=NEW.sku;
END;
CREATE TRIGGER disable_legacy_menu BEFORE UPDATE ON menu
 BEGIN SELECT RAISE(ABORT,'use outlet catalogue'); END;
PRAGMA user_version=7;
