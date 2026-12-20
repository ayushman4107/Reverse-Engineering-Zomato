"""Each transaction owns one kitchen/portion pair until the estimate is saved."""
from pathlib import Path
import logging
import time
import psycopg

def refresh(db):
    with db.transaction():
        db.execute("SET LOCAL statement_timeout='3s'")
        key=db.execute("""SELECT outlet,portions FROM prep_jobs
            ORDER BY queued,outlet,portions LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if key is None:return False
        db.execute("""INSERT INTO prep_model(outlet,portions,samples,minutes)
            SELECT %s::int,%s::int,count(*),
                round(percentile_cont(0.5) WITHIN GROUP (ORDER BY seconds)/60)
            FROM (SELECT seconds FROM prep_times
                WHERE outlet=%s AND portions=%s AND seconds BETWEEN 60 AND 7200
                ORDER BY started DESC LIMIT 30) recent
            ON CONFLICT(outlet,portions) DO UPDATE
            SET samples=excluded.samples,minutes=excluded.minutes""",key+key)
        db.execute("DELETE FROM prep_jobs WHERE outlet=%s AND portions=%s",key)
        return True

def main():
    password=Path('/run/secrets/db_password').read_text().strip()
    while True:
        try:
            with psycopg.connect(password=password,connect_timeout=5,autocommit=True,
                                 application_name='prep-worker') as db:
                while True:
                    if not refresh(db):time.sleep(1)
        except psycopg.Error:
            logging.exception("Kitchen forecast update failed. Retrying in two seconds.")
            time.sleep(2)

if __name__=='__main__':main()
