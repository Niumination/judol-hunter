#!/usr/bin/env python3
"""Stage an explicit local export; never merge or contact the network."""
import argparse
import hashlib
import json
import os
import stat
import tempfile
import shutil
from datetime import datetime, timezone
from pathlib import Path

ALLOWED = {'seeds.txt', 'enriched.jsonl', 'clusters.json'}

def stage(source: Path, destination: Path, names: list[str]) -> Path:
    source, destination = source.resolve(), destination.resolve()
    if not source.is_dir() or not destination.is_dir(): raise ValueError('source dan destination harus direktori yang ada')
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError('source dan destination harus terpisah')
    if not names or len(names) != len(set(names)) or any(n not in ALLOWED for n in names):
        raise ValueError('nama file harus unik dan berasal dari allowlist')
    for name in names:
        path=source/name
        if path.is_symlink() or not path.is_file(): raise ValueError(f'{name}: tidak ada, bukan file regular, atau symlink')
    temp = Path(tempfile.mkdtemp(prefix='.transfer-incomplete-', dir=destination)); os.chmod(temp,0o700)
    try:
        records=[]
        for name in names:
            flags=os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
            fd=os.open(source/name, flags)
            with os.fdopen(fd,'rb') as src, (temp/name).open('xb') as dst:
                before=os.fstat(src.fileno())
                if not stat.S_ISREG(before.st_mode): raise ValueError(f'{name}: bukan file regular')
                os.chmod(temp/name,0o600)
                digest=hashlib.sha256(); size=0
                while block := src.read(1024*1024):
                    dst.write(block); digest.update(block); size+=len(block)
                dst.flush(); os.fsync(dst.fileno())
                after=os.fstat(src.fileno())
                if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns) or size != before.st_size:
                    raise ValueError(f'{name}: sumber berubah saat disalin')
            records.append({'file':name, 'bytes':size, 'sha256':digest.hexdigest()})
        manifest={'format':'judol-staging-v1','created_at_utc':datetime.now(timezone.utc).isoformat(),'files':records,
                  'note':'Staging only; no merge. Verify before manual review.'}
        with (temp/'manifest.json').open('x',encoding='utf8') as fh:
            os.chmod(temp/'manifest.json',0o600); json.dump(manifest,fh,indent=2); fh.write('\n'); fh.flush(); os.fsync(fh.fileno())
        # temp name is unique; rename to a sibling derived from it, never overwrite.
        final=destination/('transfer-'+temp.name.removeprefix('.transfer-incomplete-'))
        if final.exists(): raise ValueError('tujuan staging sudah ada')
        os.rename(temp, final)
        return final
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True); raise


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source',type=Path); p.add_argument('destination',type=Path)
    p.add_argument('files',nargs='+',choices=sorted(ALLOWED)); a=p.parse_args()
    try: print(stage(a.source,a.destination,a.files))
    except (OSError,ValueError) as e: p.exit(1,f'ERROR: {e}\n')
if __name__=='__main__': main()
