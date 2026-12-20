CREATE TABLE menu(id TEXT PRIMARY KEY, price INTEGER NOT NULL, stock INTEGER NOT NULL CHECK(stock>=0), cap INTEGER NOT NULL, version INTEGER NOT NULL);
INSERT INTO menu VALUES('bowl',20000,3,3,1);
CREATE TABLE quotes(
 id TEXT PRIMARY KEY NOT NULL, customer TEXT NOT NULL, snapshot TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE sales(
 id TEXT PRIMARY KEY NOT NULL REFERENCES quotes(id), customer TEXT NOT NULL, attempt TEXT NOT NULL,
 total INTEGER NOT NULL CHECK(total>0), qty INTEGER NOT NULL CHECK(qty>0),
 stopped INTEGER NOT NULL DEFAULT 0 CHECK(stopped IN (0,1)),
 payment TEXT NOT NULL DEFAULT 'pending' CHECK(payment IN ('pending','paid','refund_due','refunded')),
 UNIQUE(customer,attempt),
 CHECK(payment NOT IN ('refund_due','refunded') OR stopped=1),
 CHECK(payment!='paid' OR stopped=0)
);
CREATE TABLE tasks(
 sale TEXT NOT NULL REFERENCES sales(id), kind TEXT NOT NULL CHECK(kind IN ('capture','refund')),
 status TEXT NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','unknown','done','void')),
 PRIMARY KEY(sale,kind)
);
CREATE TABLE receipts(
 event TEXT PRIMARY KEY NOT NULL, sale TEXT NOT NULL REFERENCES sales(id), kind TEXT NOT NULL, amount INTEGER NOT NULL
);
CREATE TABLE ledger(
 sale TEXT NOT NULL REFERENCES sales(id), kind TEXT NOT NULL, amount INTEGER NOT NULL,
 PRIMARY KEY(sale,kind),CHECK((kind='capture' AND amount>0) OR (kind='refund' AND amount<0))
);
CREATE TRIGGER fixed_quote BEFORE UPDATE ON quotes BEGIN SELECT RAISE(ABORT,'immutable quote'); END;
PRAGMA user_version=2;
