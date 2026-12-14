#!/usr/bin/env python3
"""Progress + spend: python3 scripts/progress.py [run_id=main] [--budget 55] [--watch]

--watch: every 120 s, abort the run (kill tb, run.sh, containers) if
  * completed spend > budget - 5 (in-flight tasks are not counted yet), or
  * every agent has >= MIN_DONE finished tasks and the per-agent projection (mean cost x N) > budget.
Writes logs/ABORTED.txt when it aborts. Does not change any frozen file.
"""
import glob, json, os, subprocess, sys, time
from pathlib import Path
root = Path(__file__).resolve().parents[1]
run = next((a for a in sys.argv[1:] if not a.startswith("--") and not a.replace(".", "").isdigit()), "main")
budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 55.0
MIN_DONE = 8
total_n = len((root / "subset.txt").read_text().split())

def stats():
    out = {}
    for cond in ("spell", "codex"):
        done, res, cost, toks = 0, 0, 0.0, 0
        for rj in glob.glob(str(root / ("results/tb_runs/%s-%s/*/*/results.json" % (run, cond)))):
            d = json.loads(Path(rj).read_text())
            done += 1
            res += bool(d.get("is_resolved"))
            a = Path(rj).parent / "agent-logs" / "result.json"
            if a.exists():
                r = json.loads(a.read_text())
                cost += r.get("cost_usd") or 0
                toks += (r.get("total_input_tokens") or 0) + (r.get("total_output_tokens") or 0)
        out[cond] = (done, res, cost, toks)
    return out

def report(out):
    tot = sum(v[2] for v in out.values())
    for c, (d, r, co, t) in out.items():
        print("%-6s done %d/%d  resolved %d  cost $%.2f  tokens %.2fM" % (c, d, total_n, r, co, t / 1e6))
    print("total spend so far (finished tasks) $%.2f" % tot)
    proj = sum((v[2] / v[0] * total_n) if v[0] else 0 for v in out.values())
    early = min(v[0] for v in out.values()) < MIN_DONE
    print("projection (per-agent mean x %d) $%.2f vs budget $%.0f %s" % (total_n, proj, budget,
          "(too early to judge, <%d tasks/agent)" % MIN_DONE if early else ("ABORT" if proj > budget else "ok")))
    return tot, proj, early

def abort(why):
    (root / "logs").mkdir(exist_ok=True)
    (root / "logs" / "ABORTED.txt").write_text("%s %s\n" % (time.strftime("%F %T"), why))
    subprocess.call("pkill -f 'bash ./run.sh'; pkill -f 'scripts/run_tb.py'; pkill -f 'tb run'; "
                    "docker ps -q --filter name=main- | xargs -r docker rm -f", shell=True)
    print("ABORTED:", why)

if __name__ == "__main__":
    out = stats()
    tot, proj, early = report(out)
    if "--watch" in sys.argv:
        while True:
            time.sleep(120)
            out = stats()
            tot = sum(v[2] for v in out.values())
            proj = sum((v[2] / v[0] * total_n) if v[0] else 0 for v in out.values())
            early = min(v[0] for v in out.values()) < MIN_DONE
            print(time.strftime("%T"), {k: v[0] for k, v in out.items()}, "spend %.2f proj %.2f" % (tot, proj), flush=True)
            if tot > budget - 5:
                abort("completed spend %.2f > %.0f" % (tot, budget - 5)); break
            if not early and proj > budget:
                abort("projection %.2f > %.0f" % (proj, budget)); break
            if all(v[0] >= total_n for v in out.values()):
                break
            if not os.popen("pgrep -f 'bash ./run.sh'").read().strip():
                break
