CREATE TABLE IF NOT EXISTS operations(
 sale TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('capture','refund')),
 amount INTEGER NOT NULL CHECK(amount>0),
 outcome TEXT NOT NULL CHECK(outcome IN ('approved','blocked')),
 PRIMARY KEY(sale,kind),
 CHECK(kind='capture' OR outcome='approved')
);
