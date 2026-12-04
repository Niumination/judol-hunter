#!/usr/bin/env bash
# safe-sim.sh — simulasi read-only penuh + ranking kandidat. NO takedown, NO hacking
# terhadap target, NO auto-submit, NO kirim aduan, NO modifikasi target, NO secret.
set -u
APP="${APP:-/home/ubuntu/Niumination-VpsBaik/Judol-Hunter}"
PY="$APP/.venv/bin/python"
OUT="$APP/arena303/data"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WIB="$(TZ=Asia/Jakarta date '+%Y-%m-%d %H:%M:%S %Z')"
mkdir -p "$OUT/simulation"
cd "$APP" || exit 1
export PYTHONDONTWRITEBYTECODE=1

# 1) re-cluster dari enriched read-only yang sudah ada (tidak menyentuh target baru)
"$PY" -m arena303.cli cluster --min 10 >/dev/null 2>&1 || true
# 2) dossier DRAFT (no auto-submit; no screenshot auto; no auto ACT/PAY; no secret)
"$PY" -m arena303.cli dossier --top 60 --team "${TEAM:-Niumination}" >/dev/null 2>&1 || true
# 3) takedown prep hanya draft + tracking (tidak kirim) + ranking kandidat
export STAMP="$STAMP"
export WIB="$WIB"
export APP="$APP"
"$PY" - <<'PY2'
import json, os
from pathlib import Path
app=Path(os.environ["APP"]); out=app/"arena303/data"; sim=out/"simulation"
sim.mkdir(parents=True, exist_ok=True)
stamp=os.environ.get("STAMP","manual"); wib=os.environ.get("WIB","")
clusters=json.loads((out/"clusters.json").read_text()) if (out/"clusters.json").exists() else []
def shared_hosting(h):
    h=h.lower(); return h.endswith((".pages.dev",".workers.dev",".vercel.app",".netlify.app",".web.app",".firebaseapp.com",".github.io"))
def score(c):
    pays=c.get("payments",{}) or {}
    npay=sum(len(pays.get(k,[])) for k in ("banks","ewallets","qris","va")) if isinstance(pays,dict) else 0
    deep=len(c.get("deep",[])); cls=len(c.get("independent_classes",[])); size=c.get("size",0)
    seed=c["hosts"][0] if c.get("hosts") else ""
    penalty=-3 if shared_hosting(seed) else 0
    return (cls, npay, deep, size, penalty)  # heuristic for HUMAN review, not score, not order
ranked=sorted(clusters, key=score, reverse=True)
report={
 "generated_at_utc": stamp, "generated_at_wib": wib,
 "mode":"SIMULASI READ-ONLY PENUH - tidak ada takedown, hacking target, auto-submit, kirim aduan, modifikasi target, secret. Candidate untuk review manusia, bukan order eksekusi, bukan skor panitia.",
 "cluster_count":len(clusters),
 "dossier_draft_count": len(list((out/"dossiers").glob("*/dossier.pdf"))) if (out/"dossiers").exists() else 0,
 "top_candidates":[
   {"seed":c["hosts"][0],"size":c.get("size"),"classes":c.get("independent_classes"),
    "shared_hosting_seed":shared_hosting(c["hosts"][0]),
    "payment_signals":{k:len(v) for k,v in (c.get("payments",{}) or {}).items() if isinstance(v,list) and v},
    "deep_count":len(c.get("deep",[])),"hosts_sample":c["hosts"][:5],
    "note":"unverified; manual screenshot + independent signals + masih hidup + masih ilegal + panitia; takedown manusia; no auto"}
   for c in ranked[:20]],
 "takedown_status":"draft only; tidak kirim; nomor nyata hanya setelah kamu kirim + simpan; verifikasi penerima + baseline + efek; no fake",
 "hacking_status":"read-only OSINT + recon pasif; tidak ada eksploitasi, login, transaksi, modifikasi, DEEP_WRITE; hanya path read-only yang diizinkan handbook; scope + panitia",
 "submitted":0,"auto_submit":False,"auto_takedown":False,"secret_pushed":False,
 "netra_ai_used":False,"screenshot":False,
 "recommendation":"10:00 WIB review manual + konfirmasi panitia + API key Netra + screenshot + klaster + takedown manual; no auto",
}
(sim/("simulation-"+stamp+".json")).write_text(json.dumps(report,indent=1,ensure_ascii=False))
print(json.dumps({"clusters":len(clusters),"top":len(ranked[:20]),"mode":"read-only-sim"},ensure_ascii=False))
PY2

# 4) ringkasan untuk kamu di 10:00 WIB (ke Telegram sendiri kalau notify ada; bukan submission/aduan)
if command -v judol-notify >/dev/null 2>&1; then
  judol-notify "SIMULASI read-only selesai. clusters=${CLUSTERS:-?}. Lihat arena303/data/simulation. NO takedown/hacking target, NO auto-submit, NO aduan. Review manual 10:00 WIB." >/dev/null 2>&1 || true
fi
echo "safe-sim done stamp=$STAMP wib=$WIB out=$OUT/simulation"
