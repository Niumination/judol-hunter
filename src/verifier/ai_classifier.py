"""OpenAI-compatible AI Classifier for DeepSeek Uncensored (Netra Runtime / OpenRouter / etc.).

Uses lightweight httpx directly (no heavy SDK dependency) so it stays tiny on a 20GB VPS.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Dict, Optional

import httpx

from src.database import HunterDB
from src.rules_id import compute_priority_tier

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Kamu adalah analis keamanan siber Indonesia untuk Hackathon Berantas Web Ilegal di Indo (IMPHNEN).
Tugasmu: menilai apakah sebuah halaman web AKTIF benar-benar situs ILEGAL target Indonesia agar tim kami hanya melaporkan situs berpresisi >98% ke panitia.

KATEGORI ILEGAL VALID:
- "judol": Situs perjudian online aktif (slot gacor, togel, toto macau, casino online, sportsbook/bola, dominoqq, agen/link alternatif judi).
- "judol_injected": Halaman sub-path pada situs resmi sekolah/kampus/pemerintah (.ac.id, .sch.id, .go.id, .desa.id) yang disusupi konten judi online.
- "phishing_id": Situs penipuan/phishing yang menyamar bank Indonesia (BRI/BRImo, BCA/myBCA, Mandiri/Livin, BNI/Wondr, BSI), e-wallet (DANA/OVO/GoPay), bansos/PKH/BPJS/Prakerja/Coretax/ETLE, undian/gebyar palsu, atau formulir curi PIN/OTP/Telegram.
- "pinjol_ilegal": Pinjaman online ilegal tidak berizin OJK ("tanpa BI checking", "data busuk cair", "joki pinjol", apk pinjol ilegal).
- "scam_id": Penipuan digital Indonesia (investasi bodong profit harian, lelang bea cukai palsu, penipuan apk kurir/undangan).

BUKAN ILEGAL ("benign"):
- Berita / media / blog / artikel edukasi yang membahas bahaya judol, penangkapan bandar, atau daftar pinjol OJK.
- Situs resmi pemerintah, bank, kampus (tanpa injeksi), toko online wajar, domain parkir/dijual, halaman error 404/blokir Komdigi.

Jawab HANYA dalam format JSON valid tanpa markdown:
{"verdict": "illegal"|"benign"|"uncertain", "category": "judol"|"judol_injected"|"phishing_id"|"pinjol_ilegal"|"scam_id"|"benign", "confidence": 0-100, "reason": "alasan sangat singkat dalam Bahasa Indonesia maks 130 karakter"}"""


def _ascii(value: object) -> str:
    return str(value).encode("ascii", "replace").decode()


def _extract_json_obj(raw: str) -> Optional[Dict[str, Any]]:
    text = (raw or "").strip()
    # Strip <think>...</think> blocks if reasoning model outputs them
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    # Strip markdown code fences
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[^{}]*\}", text, flags=re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    return None


async def classify_one(
    client: httpx.AsyncClient,
    *,
    api_base: str,
    api_key: str,
    model: str,
    row: Dict[str, Any],
    timeout: float = 60.0,
    attempts: int = 2,
) -> Optional[Dict[str, Any]]:
    endpoint = api_base.rstrip("/") + "/chat/completions"
    user_payload = (
        f"URL: {row['submit_url']}\n"
        f"Final URL: {row.get('final_url') or row['submit_url']}\n"
        f"HTTP Status: {row.get('http_status')}\n"
        f"Heuristic Score: {row.get('heuristic_score')}/100 ({row.get('category')})\n"
        f"Title: {(row.get('page_title') or '')[:200]}\n"
        f"Teks Halaman:\n{(row.get('page_snippet') or '')[:1100]}"
    )

    body = {
        "model": model,
        "temperature": 0.1,
        "max_tokens": 220,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_payload},
        ],
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        resp = await client.post(endpoint, headers=headers, json=body, timeout=timeout)
        if resp.status_code in (429, 503, 504) and attempts > 1:
            await asyncio.sleep(1.0)
            return await classify_one(
                client, api_base=api_base, api_key=api_key, model=model, row=row,
                timeout=timeout, attempts=attempts - 1,
            )
        if resp.status_code != 200:
            logger.warning("AI API HTTP %s: %s", resp.status_code, _ascii(resp.text[:160]))
            return None
        data = resp.json()
        if isinstance(data, dict) and data.get("error"):
            if attempts > 1:
                await asyncio.sleep(1.0)
                return await classify_one(
                    client, api_base=api_base, api_key=api_key, model=model, row=row,
                    timeout=timeout, attempts=attempts - 1,
                )
            logger.warning("AI API 200 with error body: %s", _ascii(str(data.get("error"))[:160]))
            return None
        content = data["choices"][0]["message"]["content"]
        parsed = _extract_json_obj(content)
        if not parsed:
            return None
        verdict = str(parsed.get("verdict", "uncertain")).lower()
        if verdict not in ("illegal", "benign", "uncertain"):
            verdict = "uncertain"
        category = str(parsed.get("category", "unknown")).lower()
        if category not in ("judol", "judol_injected", "phishing_id", "pinjol_ilegal", "scam_id", "benign"):
            category = row.get("category", "unknown")
        try:
            confidence = max(0, min(100, int(parsed.get("confidence", 50))))
        except (TypeError, ValueError):
            confidence = 50
        reason = re.sub(r"\s+", " ", str(parsed.get("reason", ""))).strip()[:140]
        return {
            "verdict": verdict,
            "category": category,
            "confidence": confidence,
            "reason": reason,
        }
    except Exception as exc:
        logger.warning("AI classification error for %s: %s", row.get("canonical_key"), _ascii(exc))
        return None


async def run_ai_triage(
    db: HunterDB,
    *,
    api_base: str,
    api_key: str,
    model: str,
    limit: int = 100,
    concurrency: int = 4,
    timeout: float = 60.0,
) -> Dict[str, Any]:
    """Classify live candidates & borderline sites using DeepSeek Uncensored / OpenAI-compatible API."""
    if not api_key.strip():
        raise ValueError("API Key AI belum diisi! Masukkan API Key Netra Runtime / DeepSeek di menu Pengaturan.")

    rows = db.get_candidates_for_ai(limit=limit)
    job_id = db.start_job("ai_triage", f"Menilai {len(rows)} situs dengan AI ({model})")

    metrics = {
        "processed": 0,
        "approved_ready": 0,
        "rejected_benign": 0,
        "needs_review": 0,
        "errors": 0,
    }

    if not rows:
        db.finish_job(job_id, status="completed", summary="Tidak ada kandidat menunggu penilaian AI", metrics=metrics)
        return {"job_id": job_id, "metrics": metrics}

    sem = asyncio.Semaphore(max(1, min(4, concurrency)))

    async with httpx.AsyncClient(timeout=timeout) as client:
        async def _worker(row: Dict[str, Any]) -> None:
            async with sem:
                res = await classify_one(
                    client,
                    api_base=api_base,
                    api_key=api_key,
                    model=model,
                    row=row,
                    timeout=timeout,
                )
                if not res:
                    metrics["errors"] += 1
                    return

                verdict = res["verdict"]
                conf = res["confidence"]
                cat = res["category"]
                reason = res["reason"]

                if verdict == "illegal" and conf >= 78 and cat != "judol_injected":
                    new_status = "verified_ready"
                    metrics["approved_ready"] += 1
                elif verdict == "benign" and conf >= 78:
                    new_status = "rejected_local"
                    metrics["rejected_benign"] += 1
                else:
                    new_status = "needs_review"
                    metrics["needs_review"] += 1

                new_tier = compute_priority_tier(
                    category=cat,
                    source=row["source"],
                    heuristic_score=row.get("heuristic_score", 0),
                    ai_confidence=conf,
                    ai_verdict=verdict,
                )

                db.update_ai_result(
                    row["id"],
                    verdict=verdict,
                    confidence=conf,
                    category=cat,
                    reason=reason,
                    new_status=new_status,
                    new_tier=new_tier,
                )
                metrics["processed"] += 1

        await asyncio.gather(*(_worker(r) for r in rows))

    summary = (
        f"AI selesai ({model}): {metrics['approved_ready']} Siap Submit, "
        f"{metrics['rejected_benign']} Ditolak (bukan ilegal), {metrics['needs_review']} Perlu Review"
    )
    db.finish_job(job_id, status="completed", summary=summary, metrics=metrics)
    return {"job_id": job_id, "metrics": metrics}
