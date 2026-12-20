CREATE TABLE carts(
 customer TEXT PRIMARY KEY NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
 outlet INTEGER REFERENCES outlets(id), x INTEGER NOT NULL, y INTEGER NOT NULL
);
CREATE TABLE cart_items(
 customer TEXT NOT NULL REFERENCES carts(customer),
 sku TEXT NOT NULL, qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 3),
 PRIMARY KEY(customer,sku)
);
CREATE TABLE cart_quotes(
 quote TEXT PRIMARY KEY NOT NULL REFERENCES quotes(id),
 customer TEXT NOT NULL REFERENCES carts(customer), revision INTEGER NOT NULL
);
CREATE TRIGGER require_current_cart BEFORE INSERT ON sales WHEN NOT EXISTS (
 SELECT 1 FROM cart_quotes q JOIN carts c ON c.customer=q.customer
 WHERE q.quote=NEW.id AND q.customer=NEW.customer AND c.revision=q.revision
) BEGIN SELECT RAISE(ABORT,'basket changed'); END;
CREATE TRIGGER clear_purchased_cart AFTER INSERT ON sales BEGIN
 DELETE FROM cart_items WHERE customer=NEW.customer;
 UPDATE carts SET outlet=NULL,revision=revision+1 WHERE customer=NEW.customer;
END;
PRAGMA user_version=8;
