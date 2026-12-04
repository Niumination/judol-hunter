#!/usr/bin/env python3
"""Offline checks only, NOT validation of evidence or competition compliance."""
import argparse
import hashlib
import json
from pathlib import Path


def audit(pdf_path: Path, claims_path: Path, manifest_path: Path) -> list[str]:
    errors = []
    try:
        import pymupdf
    except ImportError:
        return ["pymupdf belum terinstal; instal di lingkungan tepercaya untuk memeriksa PDF"]
    try:
        doc = pymupdf.open(pdf_path)
        texts = [p.get_text() for p in doc]
        if not texts or not any(t.strip() for t in texts):
            errors.append("PDF kosong atau tidak memiliki text layer")
    except Exception as exc:
        return [f"PDF tidak dapat dibaca: {exc}"]
    finally:
        if 'doc' in locals(): doc.close()
    try:
        claims = json.loads(claims_path.read_text(encoding='utf-8'))
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        if not isinstance(claims, dict) or not isinstance(manifest, dict):
            return ['JSON claims dan manifest harus berupa objek']
        entries = claims.get('claims')
        evidence = manifest.get('evidence')
        if not isinstance(entries, list) or not isinstance(evidence, list):
            return ['claims.claims dan manifest.evidence harus berupa array']
    except (OSError, ValueError) as exc:
        return [f"JSON tidak dapat dibaca: {exc}"]
    if not entries:
        errors.append('Tidak ada klaim untuk diaudit')
    verified = {}
    root = manifest_path.resolve().parent
    for n, item in enumerate(evidence, 1):
        if not isinstance(item, dict):
            errors.append(f'Bukti #{n} bukan objek'); continue
        code, ref, expected = item.get('item_code'), item.get('file'), item.get('sha256')
        excerpt = item.get('page_excerpt')
        if not all(isinstance(x, str) and x.strip() for x in (code, ref, expected, excerpt)):
            errors.append(f'Bukti #{n} perlu item_code, file, sha256, page_excerpt'); continue
        artifact = (root / ref).resolve()
        if not artifact.is_relative_to(root) or not artifact.is_file():
            errors.append(f'{code}: file bukti tidak ada atau di luar folder manifest'); continue
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if digest.lower() != expected.lower():
            errors.append(f'{code}: SHA-256 tidak cocok'); continue
        verified.setdefault(code, []).append(excerpt)
    seen = set()
    for item in entries:
        if not isinstance(item, dict): errors.append('Entri klaim bukan objek'); continue
        code, page = item.get('item_code'), item.get('evidence_page')
        if not isinstance(code, str) or not code: errors.append('item_code tidak valid'); continue
        if code in seen: errors.append(f'{code}: item duplikat')
        seen.add(code)
        if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= len(texts):
            errors.append(f'{code}: nomor halaman tidak valid'); continue
        excerpts = verified.get(code, [])
        if not excerpts: errors.append(f'{code}: tidak ada bukti dengan hash valid'); continue
        page_text = ' '.join(texts[page-1].split()).casefold()
        if not any(' '.join(s.split()).casefold() in page_text for s in excerpts):
            errors.append(f'{code}: kutipan tidak ditemukan pada halaman {page}')
    for field in ('tools_used', 'ai_used'):
        value, documented = claims.get(field), manifest.get(field)
        if not isinstance(value, list) or not isinstance(documented, list) or any(not isinstance(v, str) for v in value + documented):
            errors.append(f'{field}: keduanya harus berupa array string'); continue
        if sorted(value) != sorted(documented): errors.append(f'{field}: berbeda dari manifest')
        if value and not manifest.get(field + '_log'):
            errors.append(f'{field}: referensi log belum dicantumkan; wajib verifikasi manual')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pdf', 'claims', 'manifest'): parser.add_argument(name, type=Path)
    args = parser.parse_args()
    errors = audit(args.pdf, args.claims, args.manifest)
    print(json.dumps({'status': 'FAIL' if errors else 'CHECKS_PASSED_NOT_PROOF', 'errors': errors,
                      'warning': 'Pemeriksaan mekanis saja; isi bukti, log dan aturan tetap wajib diverifikasi manusia.'}, ensure_ascii=False, indent=2))
    raise SystemExit(1 if errors else 0)

if __name__ == '__main__': main()
