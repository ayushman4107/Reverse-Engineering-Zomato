CREATE TABLE customer_versions(
 sale TEXT PRIMARY KEY NOT NULL REFERENCES sales(id),
 revision INTEGER NOT NULL CHECK(revision>0)
);
INSERT INTO customer_versions SELECT id,1 FROM sales;
CREATE TRIGGER new_customer_view AFTER INSERT ON sales BEGIN
 INSERT INTO customer_versions VALUES(NEW.id,1);
END;
CREATE TRIGGER changed_payment AFTER UPDATE OF payment,stopped ON sales
 WHEN OLD.payment<>NEW.payment OR OLD.stopped<>NEW.stopped BEGIN
 UPDATE customer_versions SET revision=revision+1 WHERE sale=NEW.id;
END;
CREATE TRIGGER voided_task AFTER UPDATE OF status ON tasks
 WHEN OLD.status<>'void' AND NEW.status='void' AND NEW.kind='capture' BEGIN
 UPDATE customer_versions SET revision=revision+1 WHERE sale=NEW.sale;
END;
CREATE TRIGGER new_fulfillment AFTER INSERT ON orders BEGIN
 UPDATE customer_versions SET revision=revision+1 WHERE sale=NEW.id;
END;
CREATE TRIGGER changed_fulfillment AFTER UPDATE OF rev ON orders
 WHEN NEW.rev<>OLD.rev BEGIN
 UPDATE customer_versions SET revision=revision+1 WHERE sale=NEW.id;
END;
PRAGMA user_version=4;
