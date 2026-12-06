#!/usr/bin/env bash
# test-netra.sh — uji koneksi Netra Runtime (DeepSeek Uncensored) sebelum lomba.
# Membaca key dari .env (AI_API_KEY, cadangan NETRA_API_KEY). Key tidak pernah dicetak.
# Exit: 0 = HTTP 200 dari chat/completions, 2 = key belum diisi, 1 = gagal lain.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"

get_env() {
  local key="$1" val=""
  if [ -f "$ENV_FILE" ]; then
    val="$(grep -E "^${key}=" "$ENV_FILE" | tail -1 | cut -d= -f2- | tr -d '\r' | sed -e 's/^"//' -e 's/"$//')"
  fi
  printf '%s' "$val"
}

BASE="$(get_env AI_API_BASE)"; BASE="${BASE:-https://api.netraruntime.com/v1}"
MODEL="$(get_env AI_MODEL)"; MODEL="${MODEL:-deepseek/deepseek-v4.1-flash:uncensored}"
KEY="$(get_env AI_API_KEY)"; [ -n "$KEY" ] || KEY="$(get_env NETRA_API_KEY)"

echo "Base URL : $BASE"
echo "Model    : $MODEL"

if [ -z "$KEY" ]; then
  echo "Status   : KEY BELUM DIISI (AI_API_KEY dan NETRA_API_KEY kosong di .env)"
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$BASE/models" 2>/dev/null || echo 000)"
  echo "Probe tanpa key ke /models -> HTTP $code (401 = endpoint hidup, 000/530 = tunnel mati)"
  echo "Isi key dari halaman tim IMPHNEN ke .env, lalu jalankan ulang script ini."
  exit 2
fi

body="$(mktemp)"
trap 'rm -f "$body"' EXIT
code="$(curl -s -o "$body" -w '%{http_code}' --max-time 60 --retry 3 --retry-all-errors --retry-delay 3 "$BASE/chat/completions" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d "{\"model\": \"$MODEL\", \"max_tokens\": 16, \"messages\": [{\"role\": \"user\", \"content\": \"halo\"}]}" 2>/dev/null || echo 000)"

echo "HTTP     : $code"
echo "--- respons (maks 600 char) ---"
head -c 600 "$body"; echo
echo "-------------------------------"

if [ "$code" = "200" ]; then
  if grep -qE '"error"|"code"[[:space:]]*:[[:space:]]*(429|503|504)' "$body"; then
    echo "Status   : GAGAL — HTTP 200 tapi body berisi error kapasitas Netra. Bukan key salah. Retry dengan backoff."
    exit 1
  fi
  echo "Status   : OK — key Netra valid untuk model $MODEL"
  exit 0
fi
if [ "$code" = "503" ] || [ "$code" = "429" ]; then
  echo "Status   : GAGAL — kapasitas Netra sedang penuh / rate-limit. Bukan key salah. Retry dengan backoff; kurangi pemakaian key bersama."
  exit 1
fi
echo "Status   : GAGAL — cek key (salah/sudah dicabut), model, dan Base URL."
exit 1
