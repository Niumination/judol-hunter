#!/usr/bin/env python3
"""Verify transfer staging hashes. Not proof of origin or completeness."""
import argparse
import hashlib
import json
from pathlib import Path

ALLOWED={'seeds.txt','enriched.jsonl','clusters.json'}
def verify(path:Path):
    errors=[]
    try:
        if path.is_symlink() or not path.is_dir(): raise ValueError('staging harus direktori, bukan symlink')
        mf=path/'manifest.json'
        if mf.is_symlink() or not mf.is_file(): raise ValueError('manifest tidak valid')
        manifest=json.loads(mf.read_text(encoding='utf8')); entries=manifest.get('files')
        if manifest.get('format')!='judol-staging-v1' or not isinstance(entries,list) or not entries: raise ValueError('format manifest tidak valid')
        seen=set()
        for item in entries:
            if not isinstance(item,dict): raise ValueError('entry bukan objek')
            n=item.get('file')
            if n not in ALLOWED or n in seen: raise ValueError('nama duplikat atau tidak diizinkan')
            seen.add(n); f=path/n
            if f.is_symlink() or not f.is_file(): errors.append(f'{n}: file tidak ada atau symlink'); continue
            h=hashlib.sha256(); size=0
            with f.open('rb') as fh:
                for chunk in iter(lambda:fh.read(1024*1024), b''): h.update(chunk); size+=len(chunk)
            if size!=item.get('bytes') or h.hexdigest()!=item.get('sha256'): errors.append(f'{n}: hash atau ukuran berbeda')
        extra={p.name for p in path.iterdir()} - seen - {'manifest.json'}
        if extra: errors.append('ada file tambahan yang tidak tercatat')
    except (OSError,ValueError,TypeError,AttributeError) as e: errors.append(str(e))
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('staging',type=Path); a=p.parse_args()
    errs=verify(a.staging); print(json.dumps({'errors':errs,'warning':'Hash bukan bukti asal; jangan merge otomatis.'},indent=2,ensure_ascii=False))
    raise SystemExit(1 if errs else 0)
if __name__=='__main__': main()
