#!/usr/bin/env python3
"""Single-host shared request-start limiter. Gate only; does not call an API."""
import argparse
import json
import math
import os
import sqlite3
import time
from pathlib import Path

LIMIT=25  # reserve margin under 30 RPM; one gate database per team key
WINDOW=60.0

def reserve(db_path:Path, now:float|None=None) -> dict:
    now=time.time() if now is None else now
    if not math.isfinite(now) or now<0: raise ValueError('waktu tidak valid')
    if not db_path.parent.is_dir(): raise ValueError('direktori DB harus sudah ada dan privat')
    if db_path.is_symlink(): raise ValueError('DB tidak boleh symlink')
    fd=os.open(db_path,os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600); os.close(fd)
    conn=sqlite3.connect(db_path,timeout=10,isolation_level=None)
    try:
        conn.execute('PRAGMA busy_timeout=10000')
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('CREATE TABLE IF NOT EXISTS attempts (started REAL NOT NULL)')
        newest=conn.execute('SELECT MAX(started) FROM attempts').fetchone()[0]
        if newest is not None and newest > now:
            conn.execute('COMMIT')
            return {'ok':False,'retry_after_seconds':math.ceil(newest-now+WINDOW),'reason':'jam mundur; tunggu atau investigasi'}
        conn.execute('DELETE FROM attempts WHERE started <= ?', (now-WINDOW,))
        count, oldest=conn.execute('SELECT COUNT(*), MIN(started) FROM attempts').fetchone()
        if count >= LIMIT:
            wait=max(1,math.ceil(oldest+WINDOW-now))
            conn.execute('COMMIT')
            return {'ok':False,'retry_after_seconds':wait,'reason':'limit 25 starts per 60 detik'}
        conn.execute('INSERT INTO attempts(started) VALUES (?)',(now,));conn.execute('COMMIT')
        return {'ok':True,'remaining_in_window':LIMIT-count-1,'note':'Satu slot dipakai, termasuk request gagal.'}
    except BaseException:
        if conn.in_transaction: conn.execute('ROLLBACK')
        raise
    finally: conn.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);a=p.parse_args()
    try:
        r=reserve(a.db);print(json.dumps(r,ensure_ascii=False));raise SystemExit(0 if r['ok'] else 2)
    except (OSError,ValueError,sqlite3.Error) as e:p.exit(1,f'ERROR: {e}\n')
if __name__=='__main__':main()
