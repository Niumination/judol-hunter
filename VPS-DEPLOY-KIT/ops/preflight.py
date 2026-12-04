#!/usr/bin/env python3
"""Read-only local environment inventory, no network and no secret values."""
import argparse
import importlib.util
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--role', choices=['discovery','factory'], required=True)
    a = ap.parse_args(); path = a.repo.expanduser().resolve()
    if not path.is_dir(): ap.exit(1,'ERROR: repo tidak ditemukan\n')
    usage = shutil.disk_usage(path)
    modules = ['httpx','fastapi','reportlab','playwright','pymupdf','pytest']
    inventory = {'role':a.role,'repository':str(path), 'timestamp_utc':datetime.now(timezone.utc).isoformat(),
      'python_version':sys.version.split()[0], 'disk_free_bytes':usage.free,
      'repo_expected_files':{x:(path/x).is_file() for x in ['cli.py','arena303/cli.py','requirements.txt']},
      'env_file_exists':(path/'.env').is_file(),
      'env_permissions_octal':oct((path/'.env').stat().st_mode & 0o777) if (path/'.env').is_file() else None,
      'database_file_exists':(path/'data/hunter.db').is_file(),
      'modules_available':{x:importlib.util.find_spec(x) is not None for x in modules},
      'programs_available':{x:bool(shutil.which(x)) for x in ['git','rsync','ssh']},
      'notes':['Pemeriksaan pasif lokal; tidak membaca isi .env atau melakukan panggilan jaringan.',
               'Tidak memverifikasi service, cakupan, izin, token, jadwal, integritas DB atau kelayakan submission.']}
    print(json.dumps(inventory,indent=2,ensure_ascii=False))
    if not all(inventory['repo_expected_files'].values()): raise SystemExit(1)
if __name__=='__main__': main()
