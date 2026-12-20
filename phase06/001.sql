CREATE TABLE orders (
 id TEXT PRIMARY KEY NOT NULL,
 rev INTEGER NOT NULL CHECK(rev > 0),
 stage TEXT NOT NULL CHECK(stage IN ('placed','cooking','ready','en_route','delivered','cancelled','refused')),
 rider TEXT,
 generation INTEGER NOT NULL,
 CHECK(stage != 'en_route' OR rider IS NOT NULL),
 CHECK(stage IN ('cooking','ready','en_route') OR rider IS NULL)
);
CREATE UNIQUE INDEX one_trip ON orders(rider) WHERE rider IS NOT NULL;
CREATE TABLE outbox (
 event INTEGER PRIMARY KEY,
 request TEXT UNIQUE NOT NULL,
 payload TEXT NOT NULL,
 oid TEXT NOT NULL REFERENCES orders(id),
 rev INTEGER NOT NULL,
 snapshot TEXT NOT NULL,
 lease_until INTEGER DEFAULT 0,
 token INTEGER DEFAULT 0,
 sent INTEGER DEFAULT 0,
 UNIQUE(oid,rev)
);
CREATE INDEX pending ON outbox(event) WHERE sent=0;
PRAGMA user_version=1;
