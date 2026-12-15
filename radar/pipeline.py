"""Coleta → enriquecimento → deduplicação → SQLite.

    python -m radar.pipeline                       # todas as fontes
    python -m radar.pipeline --sources github remotive
    python -m radar.pipeline --gupy-max 50         # coleta rápida da Gupy
"""
from __future__ import annotations

import argparse
import sys
import time
import uuid
from pathlib import Path

from radar.collectors import COLLECTORS
from radar.http import save_raw
from radar.storage import connect, now_iso, save_run, upsert_jobs


def run(sources: list[str] | None = None, db_path: Path | None = None, collectors: dict | None = None,
        save_raw_json: bool = True, verbose: bool = True) -> dict:
    """Executa a coleta. `collectors` permite injetar coletores (usado nos testes)."""
    log = print if verbose else (lambda *a, **k: None)
    sources = sources or list(COLLECTORS)
    collectors = collectors or {name: COLLECTORS[name]() for name in sources}
    run_id, started = uuid.uuid4().hex[:8], now_iso()
    stats: dict = {"sources": {}}
    log(f"🛰️  Radar de Vagas: execução {run_id}")

    with connect(db_path) as con:
        for name, collector in collectors.items():
            t0 = time.perf_counter()
            log(f"▶ {name}: coletando...")
            result = collector.collect()
            if save_raw_json and result.jobs:
                save_raw(name, [j.to_dict() for j in result.jobs])
            counts = upsert_jobs(con, result.jobs, seen_at=started)
            stats["sources"][name] = {
                "jobs": len(result.jobs), "requests": result.requests, "errors": result.errors[:10],
                "seconds": round(time.perf_counter() - t0, 1), **counts,
            }
            log(f"  {len(result.jobs)} vagas · {counts['new']} novas · {counts['updated']} atualizadas · "
                f"{counts['duplicates']} duplicadas · {result.requests} requisições"
                + (f" · ⚠️ {len(result.errors)} erros" if result.errors else ""))
            for err in result.errors[:3]:
                log(f"    ⚠️ {err}")
        total = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        stats["total_in_db"] = total
        save_run(con, run_id, started, stats)
    log(f"✅ Concluído: {total} vagas no banco")
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Radar de Vagas: coleta de vagas de tecnologia")
    parser.add_argument("--sources", nargs="+", choices=list(COLLECTORS), help="fontes a coletar")
    parser.add_argument("--gupy-max", type=int, help="máximo de vagas por termo na Gupy")
    args = parser.parse_args(argv)

    collectors = None
    if args.gupy_max:
        sources = args.sources or list(COLLECTORS)
        collectors = {n: (COLLECTORS[n](max_per_term=args.gupy_max) if n == "gupy" else COLLECTORS[n]())
                      for n in sources}
    stats = run(sources=args.sources, collectors=collectors)
    all_failed = all(s["jobs"] == 0 and s["errors"] for s in stats["sources"].values())
    return 1 if all_failed else 0


if __name__ == "__main__":
    sys.exit(main())
