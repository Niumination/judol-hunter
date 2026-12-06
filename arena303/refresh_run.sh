#!/usr/bin/env bash
# refresh_run.sh — one-shot latest-candidate pipeline for the current submit window.
# Read-only against targets. No auto-submit. Produces a fresh Mac bundle.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=".venv/bin/python"
STAMP="$(TZ=Asia/Jakarta date +%Y%m%d-%H%M)"
RUN="arena303/data/runs/refresh-$STAMP"
mkdir -p "$RUN"
LOG="$RUN/run.log"
exec > >(tee -a "$LOG") 2>&1
echo "[refresh] start $STAMP WIB"

# 1. newest verified roots not already enriched, excluding submitted seed
echo "[1/9] select newest candidates"
$PY - "$RUN" <<'PY'
import json, sqlite3, sys
from pathlib import Path
run=Path(sys.argv[1]); root=Path('.')
db=root/'data/hunter.db'
done=set()
en=root/'arena303/data/enriched.jsonl'
if en.exists():
    for line in en.read_text(encoding='utf-8').splitlines():
        if line.strip():
            try: done.add(json.loads(line).get('url'))
            except Exception: pass
con=sqlite3.connect(f'file:{db}?mode=ro', uri=True)
con.row_factory=sqlite3.Row
rows=con.execute("""select submit_url, host, root_domain, heuristic_score, tier, page_title
from urls where status='verified_ready' and category='judol'
  and verified_at >= datetime('now','-8 hours')
order by heuristic_score desc, id desc limit 2500""").fetchall()
seen=set(); out=[]
for r in rows:
    url=r['submit_url']
    if url in done: continue
    rootd=(r['root_domain'] or r['host'] or '').lower()
    if rootd in seen: continue
    seen.add(rootd); out.append(dict(r))
(run/'seeds-new.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out),encoding='utf-8')
print('new_urls',len(out),'done_skipped',len(rows)-len(out))
PY

# 2. enrich append-only; skip URLs already present
echo "[2/9] enrich"
$PY - <<'PY'
import asyncio, json
from pathlib import Path
from arena303.enrich import Enricher, load_done
inp=Path('arena303/data/runs')/sorted(Path('arena303/data/runs').glob('refresh-*'))[-1].name/'seeds-new.jsonl'
urls=[json.loads(l)['submit_url'] for l in inp.read_text().splitlines() if l.strip()]
out=Path('arena303/data/enriched.jsonl')
done=load_done(out)
todo=[u for u in urls if u not in done]
print('enrich_pending',len(todo),'of',len(urls))
if todo:
    n=asyncio.run(Enricher(concurrency=20).enrich_many(todo,out))
    print('enriched',n)
PY

# 3. cluster + rank
echo "[3/9] cluster/rank"
$PY -m arena303.cli cluster --min 3
$PY -m arena303.cli rank --top 100 --json > "$RUN/rank.json"

# 4. provisional dossiers (screenshots may not exist yet)
echo "[4/9] provisional dossiers"
FOUND="$(TZ=Asia/Jakarta date -Iseconds)"
$PY -m arena303.cli dossier --top 80 --team Niumination --found-at "$FOUND"

# 5. provisional queue to know exactly which screenshots to capture
echo "[5/9] provisional queue"
$PY arena303/coord_build.py --top 60 --team Niumination \
  --exclude "7sistersfoundation.pages.dev,uangme.id" --out "arena303/data/coord"

# 6. real screenshots for primary+backup
echo "[6/9] screenshots"
$PY arena303/screenshots.py --all --concurrency 5

# 7. final dossiers with screenshots
echo "[7/9] final dossiers"
FOUND="$(TZ=Asia/Jakarta date -Iseconds)"
$PY -m arena303.cli dossier --top 80 --team Niumination --found-at "$FOUND"

# 8. final queue + validate
echo "[8/9] final queue/validate"
$PY arena303/coord_build.py --top 60 --team Niumination \
  --exclude "7sistersfoundation.pages.dev,uangme.id" --out "arena303/data/coord"
$PY arena303/validate_submission.py > "$RUN/validate.txt" 2>&1 || { tail -30 "$RUN/validate.txt"; exit 1; }

# 9. package + notify Mac
echo "[9/9] package"
TAR="/tmp/judol-sync-vps-$STAMP.tgz"
tar -C arena303/data/coord -czf "$TAR" manifest.json queue.jsonl backup.jsonl RUNLOG.md outbox
sha256sum "$TAR" > "$TAR.sha256"
if command -v tailscale >/dev/null 2>&1; then
  tailscale file cp "$TAR" "$TAR.sha256" zhalls-macbook-pro: 2>/dev/null || true
fi
set -a; [ -f .env ] && . ./.env; set +a
MSG="[JUDOL-HUNTER] BUNDLE TERBARU
run: refresh-$STAMP
queue: $(wc -l < arena303/data/coord/queue.jsonl) primary / $(wc -l < arena303/data/coord/backup.jsonl) backup
validator: $(tail -1 "$RUN/validate.txt")
tar: $TAR
sha256: $(cut -d' ' -f1 "$TAR.sha256")
Aksi Mac: ambil bundle, susun submit manual; jeda 5 menit."
if command -v judol-notify >/dev/null 2>&1; then judol-notify "$MSG" || true; fi
echo "$MSG"
echo "[refresh] done $STAMP WIB"
