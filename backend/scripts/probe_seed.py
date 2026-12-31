"""Re-run one randomized seed with larger backtracking limits (diagnostics for unresolved cases).

Usage: .venv\\Scripts\\python.exe scripts\\probe_seed.py 41 20000 200000 2000000
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.backtracking import schedule_backtracking  # noqa: E402
from engine.datasets.random_cases import generate_random_case  # noqa: E402

seed = int(sys.argv[1])
p = generate_random_case(seed).problem
for limit in [int(x) for x in sys.argv[2:]] or [20_000, 200_000]:
    r = schedule_backtracking(p, time_limit_s=60, node_limit=limit)
    print(f"seed={seed} node_limit={limit:>9} status={r.status:<13} scheduled={r.scheduled_count}/{len(p.sessions)} "
          f"nodes={r.stats['nodes']} exhausted={r.stats['exhausted']} {r.runtime_ms:.0f} ms")
