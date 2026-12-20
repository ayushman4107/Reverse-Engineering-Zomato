CREATE FUNCTION commit_cart() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM withdrawn_offers WHERE quote=NEW.id) THEN RAISE EXCEPTION 'offer withdrawn'; END IF;
 UPDATE carts SET revision=revision+1,outlet=NULL WHERE customer=NEW.customer
 AND revision=(SELECT revision FROM cart_quotes WHERE quote=NEW.id AND customer=NEW.customer);
 IF NOT FOUND THEN RAISE EXCEPTION 'basket changed'; END IF;
 DELETE FROM cart_items WHERE customer=NEW.customer;
 RETURN NEW;
END $$;
CREATE TRIGGER commit_cart BEFORE INSERT ON sales FOR EACH ROW EXECUTE FUNCTION commit_cart();
CREATE FUNCTION roll_stock() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (NEW.price,NEW.active,NEW.label) IS DISTINCT FROM (OLD.price,OLD.active,OLD.label) THEN NEW.version=OLD.version+1; END IF;
 UPDATE outlets SET available=available+NEW.stock*NEW.active-OLD.stock*OLD.active WHERE id=NEW.outlet;
 RETURN NEW;
END $$;
CREATE TRIGGER roll_stock BEFORE UPDATE ON dishes FOR EACH ROW EXECUTE FUNCTION roll_stock();
CREATE FUNCTION start_cooking() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.stage='placed' AND NEW.stage='cooking' THEN
  INSERT INTO preparation SELECT NEW.id,qty,NEW.rev FROM sales WHERE id=NEW.id;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER start_cooking AFTER UPDATE ON orders FOR EACH ROW EXECUTE FUNCTION start_cooking();

