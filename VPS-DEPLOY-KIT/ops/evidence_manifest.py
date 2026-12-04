#!/usr/bin/env python3
"""Make or verify an offline evidence manifest; not an authenticity verifier."""
import argparse
import hashlib
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path


def digest_file(root: Path, name: str):
    if not isinstance(name,str) or not name or Path(name).is_absolute(): raise ValueError('path harus relatif')
    p=root/name
    if any(part == '..' for part in Path(name).parts): raise ValueError('path tidak boleh mengandung ..')
    # Refuse symlink at every component, not just the final file.
    current=root
    for part in Path(name).parts:
        current=current/part
        if current.is_symlink(): raise ValueError(f'symlink tidak diizinkan: {name}')
    if not p.resolve().is_relative_to(root) or not p.is_file(): raise ValueError(f'file tidak valid: {name}')
    fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)); h=hashlib.sha256()
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode): raise ValueError('bukan file regular')
        size=0
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk); size+=len(chunk)
        after=os.fstat(f.fileno())
        if (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns) or size!=before.st_size:
            raise ValueError(f'file berubah saat hashing: {name}')
    return h.hexdigest(),size


def create(root: Path, metadata: dict):
    root=root.resolve()
    if not root.is_dir(): raise ValueError('direktori bukti tidak ada')
    if not isinstance(metadata, dict): raise ValueError('metadata harus objek JSON')
    entries=metadata.get('evidence')
    if not isinstance(entries,list) or not entries: raise ValueError('evidence harus array tidak kosong')
    result=[]; seen=set()
    for e in entries:
        if not isinstance(e,dict): raise ValueError('setiap bukti harus objek')
        for k in ('id','file','source','captured_at','method','review_status'):
            if not isinstance(e.get(k),str) or not e[k].strip(): raise ValueError(f'{k} harus terisi')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',e['id']) or e['id'] in seen: raise ValueError('id tidak valid atau duplikat')
        seen.add(e['id'])
        if datetime.fromisoformat(e['captured_at'].replace('Z','+00:00')).tzinfo is None: raise ValueError('captured_at membutuhkan timezone')
        if e['review_status'] not in ('unreviewed','reviewed'): raise ValueError('review_status tidak dikenal')
        sha,size=digest_file(root,e['file'])
        result.append({k:e[k] for k in ('id','file','source','captured_at','method','review_status')} | {'sha256':sha,'bytes':size})
    return {'format':'evidence-manifest-v1','created_at_utc':datetime.now(timezone.utc).isoformat(), 'evidence':result}


def verify(root:Path, manifest:dict):
    if not isinstance(manifest, dict): return ['manifest harus objek JSON']
    errors=[]; entries=manifest.get('evidence')
    if manifest.get('format')!='evidence-manifest-v1' or not isinstance(entries,list) or not entries: return ['format atau evidence tidak valid']
    seen=set()
    for e in entries:
        try:
            if not isinstance(e,dict): raise ValueError('entry bukan objek')
            ident=e.get('id')
            if not isinstance(ident,str) or ident in seen: raise ValueError('id tidak valid/duplikat')
            seen.add(ident)
            sha,size=digest_file(root.resolve(),e.get('file'))
            if sha != e.get('sha256') or size != e.get('bytes'): raise ValueError('hash atau ukuran berbeda')
        except (ValueError,OSError,TypeError) as exc: errors.append(f'{e.get("id", "?") if isinstance(e,dict) else "?"}: {exc}')
    return errors


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    c=sub.add_parser('create'); c.add_argument('root',type=Path); c.add_argument('metadata',type=Path); c.add_argument('output',type=Path)
    v=sub.add_parser('verify'); v.add_argument('root',type=Path); v.add_argument('manifest',type=Path)
    a=p.parse_args()
    try:
        if a.action=='create':
            data=create(a.root,json.loads(a.metadata.read_text(encoding='utf8')))
            fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w',encoding='utf8') as f: json.dump(data,f,indent=2,ensure_ascii=False); f.write('\n')
            print('Manifest dibuat; bukti dan metadata tetap perlu review manusia.')
        else:
            errors=verify(a.root,json.loads(a.manifest.read_text(encoding='utf8')))
            print(json.dumps({'errors':errors,'warning':'Hash tidak membuktikan keaslian, cakupan, waktu, atau kecukupan bukti.'},ensure_ascii=False,indent=2))
            if errors: raise SystemExit(1)
    except (OSError,ValueError,TypeError) as e: p.exit(1,f'ERROR: {e}\n')
if __name__=='__main__':main()
