#!/usr/bin/env python3
"""Generate review-only draft PDF and claims JSON from explicit operator data.
No evidence collection, score, AI calls, or automatic submission.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4


def text(value, label, maxlen=160):
    if not isinstance(value, str) or not value.strip() or len(value) > maxlen or '\n' in value or '\r' in value:
        raise ValueError(f'{label}: wajib teks satu baris, 1-{maxlen} karakter')
    if not all(32 <= ord(c) <= 126 for c in value):
        raise ValueError(f'{label}: hanya karakter ASCII cetak didukung oleh font PDF')
    return value.strip()


def create(input_path: Path, out: Path):
    data = json.loads(input_path.read_text(encoding='utf8'))
    if not isinstance(data, dict): raise ValueError('Input harus objek JSON')
    fields = {k: text(data.get(k), k) for k in ('team', 'submission_id', 'seed_domain', 'category_claim', 'found_at')}
    dt = datetime.fromisoformat(fields['found_at'].replace('Z','+00:00'))
    if dt.tzinfo is None: raise ValueError('found_at harus memiliki zona waktu eksplisit')
    items = data.get('claims')
    if not isinstance(items, list) or not 1 <= len(items) <= 50: raise ValueError('claims harus berisi 1-50 item')
    tools = data.get('tools_used', []); ai = data.get('ai_used', [])
    if not isinstance(tools, list) or not isinstance(ai, list): raise ValueError('tools_used dan ai_used harus array')
    for group in (tools, ai):
        for val in group: text(val, 'atribusi')
    logs = {}
    for field, values in [('tools_used', tools), ('ai_used', ai)]:
        logs[field+'_log'] = text(data.get(field+'_log'), field+'_log') if values else ''
    root = input_path.resolve().parent
    prepared = []; seen = set()
    for item in items:
        if not isinstance(item, dict): raise ValueError('Klaim harus objek')
        code = text(item.get('item_code'), 'item_code', 40)
        if not re.fullmatch(r'[A-Z][A-Z0-9_]*', code) or code in seen: raise ValueError(f'Kode duplikat/tidak valid: {code}')
        seen.add(code)
        excerpt = text(item.get('page_excerpt'), 'page_excerpt', 90)
        note = text(item.get('operator_note'), 'operator_note', 120)
        source = text(item.get('source'), 'source', 120)
        captured = text(item.get('captured_at'), 'captured_at', 40)
        if datetime.fromisoformat(captured.replace('Z','+00:00')).tzinfo is None: raise ValueError('captured_at perlu zona waktu')
        ref = text(item.get('file'), 'file', 200)
        expected = text(item.get('sha256'), 'sha256', 64).lower()
        if not re.fullmatch(r'[0-9a-f]{64}', expected): raise ValueError(f'{code}: SHA-256 tidak valid')
        artifact = (root/ref).resolve()
        if not artifact.is_relative_to(root) or not artifact.is_file(): raise ValueError(f'{code}: artefak tidak ditemukan/di luar direktori')
        h = hashlib.sha256()
        with artifact.open('rb') as fh:
            for chunk in iter(lambda: fh.read(1024*1024), b''): h.update(chunk)
        if h.hexdigest() != expected: raise ValueError(f'{code}: SHA-256 tidak cocok')
        prepared.append({'item_code':code, 'page_excerpt':excerpt, 'operator_note':note, 'source':source,
                         'captured_at':captured,'file':ref,'sha256':expected})
    out.mkdir(parents=True, exist_ok=True)
    # Output lives alongside evidence so relative paths in manifest still resolve.
    if out.resolve() != root: raise ValueError('Output harus sama dengan direktori file input agar referensi bukti tetap valid')
    for name in ('DRAFT-REVIEW.pdf','DRAFT-claims.json','DRAFT-manifest.json'):
        if (out/name).exists(): raise ValueError(f'File sudah ada: {name}; hindari overwrite')
    pdf = out/'DRAFT-REVIEW.pdf'; c = canvas.Canvas(str(pdf), pagesize=A4)
    def line(y, value, size=10):
        width = c.stringWidth(value, 'Helvetica', size)
        if width > 510: size *= 510 / width
        c.setFont('Helvetica', size); c.drawString(40, y, value)
    def banner(page):
        c.setFillColorRGB(.7,0,0); line(800, 'DRAFT - TINJAU MANUSIA - JANGAN SUBMIT', 14)
        c.setFillColorRGB(0,0,0); line(25, f'Halaman {page}', 9)
    banner(1); line(760, 'Dossier draft: metadata disediakan operator', 12)
    for i, (key,val) in enumerate(fields.items()): line(730-i*22, f'{key}: {val[:85]}')
    line(560, 'Dokumen ini bukan verifikasi klaim, identitas, atau skor.')
    line(540, 'Artefak eksternal tidak dilampirkan; cek akses dan privasi secara manual.')
    c.showPage()
    for page, item in enumerate(prepared, 2):
        banner(page); line(760, 'Item: '+item['item_code'], 12)
        line(725, 'Kutipan: '+item['page_excerpt'])
        line(700, 'Catatan operator: '+item['operator_note'])
        line(675, 'Sumber: '+item['source'])
        line(650, 'Waktu pengambilan: '+item['captured_at'])
        line(625, 'SHA-256 artefak: '+item['sha256'], 9)
        c.showPage()
    c.save()
    claims = {**fields, 'claims':[{'item_code':x['item_code'],'evidence_page':i} for i,x in enumerate(prepared,2)], 'tools_used':tools, 'ai_used':ai}
    manifest = {'evidence':[{k:x[k] for k in ('item_code','file','sha256','page_excerpt')} for x in prepared],
                'tools_used':tools,'ai_used':ai,**logs}
    (out/'DRAFT-claims.json').write_text(json.dumps(claims,indent=2,ensure_ascii=False),encoding='utf8')
    (out/'DRAFT-manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf8')
    return pdf


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('input',type=Path); args=ap.parse_args()
    try: print('DRAFT ONLY:', create(args.input, args.input.resolve().parent))
    except (ValueError, OSError, TypeError) as e: ap.exit(1, f'ERROR: {e}\n')
if __name__ == '__main__': main()
