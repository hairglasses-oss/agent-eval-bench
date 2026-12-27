"""eval-bench command line.

  eval-bench controls --tasks FILE
  eval-bench run      --tasks FILE --policy P --budget N [model options]
  eval-bench ab       --tasks FILE --a P --b P --budget N [model options] [--fail-if-worse]
  eval-bench compare  A.json B.json
  eval-bench team-controls --tasks FILE
  eval-bench team-run      --tasks FILE [--config worker+reviewer ...] [--seeds N] [--json|--md]
  eval-bench team-compare  --tasks FILE --a worker+reviewer --b worker+reviewer [--seeds N] [--fail-if-worse]
  eval-bench team-sweep    --tasks FILE [--worker W ...] [--size 1|2 ...] [--budget N ...] [--seeds N] [--json|--md]

Model options: --model lookup|command, --cmd "COMMAND", --timeout S, --keep-home.
Report files are written only with --out FILE --apply; without --apply the
command says what it would write. Exit codes: 0 ok, 1 bad input, 2 B is
significantly worse (with --fail-if-worse), 3 a red control failed, 4 runs
cannot be compared.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
import tempfile
from pathlib import Path

from . import models
from .runner import ControlFailure, Mismatch, compare, require_controls, run, task_set_digest
from .tasks import TaskFileError, load_tasks
from .team import report as team_report
from .team import runner as team_runner
from .team import sweep as team_sweep
from .team.agents import DEFAULT_CONFIGS
from .team.task import load_team_tasks

DEFAULT_BUDGET = 400


def _write(path: str, text: str, apply: bool) -> str:
    p = Path(path)
    if not apply:
        return f"dry-run: would write {len(text.encode())} bytes to {p} (add --apply)"
    if p.is_symlink():
        raise OSError(f"refusing to write through symlink {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    note = ""
    if p.exists():
        stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = p.with_name(f"{p.name}.bak.{stamp}")
        os.replace(p, backup)
        note = f" (previous copy kept as {backup.name})"
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=f".{p.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return f"wrote {p}{note}"


def _model(args: argparse.Namespace):
    if args.model == "lookup":
        return models.lookup, "lookup"
    if not args.cmd:
        raise ValueError("--model command needs --cmd")
    return models.CommandModel(args.cmd, timeout=args.timeout, isolate_home=not args.keep_home), f"command:{args.cmd}"


def _load(args: argparse.Namespace):
    tasks = load_tasks(args.tasks)
    return tasks, Path(args.tasks).name, task_set_digest(args.tasks)


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _run_text(r: dict) -> str:
    s = r["summary"]
    c = s["counts"]
    lo, hi = s["passRate95"]
    return (
        f"{r['policy']:<9} budget={r['budget']:<5} model={r['model']}  "
        f"pass {c['pass']}/{s['n']} ({_pct(s['passRate'])}, 95% CI {_pct(lo)}-{_pct(hi)})  "
        f"wrong {c['wrong']}  missing {c['missing']}  error {c['error']}"
    )


def _compare_text(c: dict) -> str:
    lines = [
        f"A {c['a']['policy']}: {_pct(c['a']['passRate'])}   B {c['b']['policy']}: {_pct(c['b']['passRate'])}   delta {c['delta'] * 100:+.1f} pts",
        f"paired: B wins {c['wins']}, B losses {c['losses']}, ties {c['ties']}, exact sign test p={c['signTestP']:.4g}",
    ]
    kinds = sorted(set(c["a"]["byKind"]) | set(c["b"]["byKind"]))
    for k in kinds:
        ka = c["a"]["byKind"].get(k, {"n": 0, "pass": 0})
        kb = c["b"]["byKind"].get(k, {"n": 0, "pass": 0})
        lines.append(f"  {k:<14} A {ka['pass']}/{ka['n']}   B {kb['pass']}/{kb['n']}")
    if c["errors"]:
        lines.append(f"warning: {c['errors']} task runs errored and count as failures")
    return "\n".join(lines)


def _emit(obj: dict, text: str, args: argparse.Namespace) -> None:
    out = json.dumps(obj, indent=2) + "\n"
    print(out if args.json else text, end="" if args.json else "\n")
    if getattr(args, "out", None):
        print(_write(args.out, out, args.apply), file=sys.stderr)


def cmd_controls(args):
    tasks, _, _ = _load(args)
    checks = require_controls(tasks)
    _emit({"controls": checks}, "\n".join(f"ok  {c['control']}" for c in checks), args)
    return 0


def cmd_run(args):
    tasks, name, digest = _load(args)
    require_controls(tasks)
    model, model_name = _model(args)
    r = run(tasks, policy=args.policy, budget=args.budget, model=model, model_name=model_name, task_set=name, task_set_sha256=digest)
    _emit(r, _run_text(r), args)
    return 0


def cmd_ab(args):
    tasks, name, digest = _load(args)
    require_controls(tasks)
    model, model_name = _model(args)
    common = dict(budget=args.budget, model=model, model_name=model_name, task_set=name, task_set_sha256=digest)
    ra = run(tasks, policy=args.a, **common)
    rb = run(tasks, policy=args.b, **common)
    c = compare(ra, rb)
    _emit(c, "\n".join([_run_text(ra), _run_text(rb), _compare_text(c)]), args)
    if args.fail_if_worse and c["losses"] > c["wins"] and c["signTestP"] < args.alpha:
        print(f"B ({args.b}) is significantly worse than A ({args.a})", file=sys.stderr)
        return 2
    return 0


def cmd_compare(args):
    runs = []
    for p in (args.run_a, args.run_b):
        try:
            runs.append(json.loads(Path(p).read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            raise Mismatch(f"{p}: cannot read run file ({exc})") from None
    c = compare(*runs)
    _emit(c, _compare_text(c), args)
    return 0


def _team_load(args: argparse.Namespace):
    return load_team_tasks(args.tasks), Path(args.tasks).name, team_runner.task_set_digest(args.tasks)


def _team_emit(rep: dict, text: str, args: argparse.Namespace) -> None:
    js = team_report.render_json(rep)
    md = team_report.render_markdown(rep)
    if args.json:
        print(js, end="")
    elif args.md:
        print(md, end="")
    else:
        print(text)
    if args.out:
        print(_write(args.out, js, args.apply), file=sys.stderr)
    if args.md_out:
        print(_write(args.md_out, md, args.apply), file=sys.stderr)


def cmd_team_controls(args):
    tasks, _, _ = _team_load(args)
    checks = team_runner.require_controls(tasks)
    print("\n".join(f"ok  {c['control']}" for c in checks))
    return 0


def cmd_team_run(args):
    tasks, name, digest = _team_load(args)
    team_runner.require_controls(tasks)
    runs = [
        team_runner.run_suite(tasks, cfg, seeds=args.seeds, task_set=name, task_set_sha256=digest)
        for cfg in (args.config or list(DEFAULT_CONFIGS))
    ]
    rep = team_report.make_report(name, len(tasks), args.seeds, runs, [])
    _team_emit(rep, team_report.render_text(rep), args)
    return 0


def cmd_team_compare(args):
    tasks, name, digest = _team_load(args)
    team_runner.require_controls(tasks)
    ra, rb = (
        team_runner.run_suite(tasks, cfg, seeds=args.seeds, task_set=name, task_set_sha256=digest)
        for cfg in (args.a, args.b)
    )
    c = team_report.compare_runs(ra, rb)
    rep = team_report.make_report(name, len(tasks), args.seeds, [ra, rb], [c])
    _team_emit(rep, team_report.render_text(rep), args)
    worse = [k for k in ("completion", "falseAcceptance") if c[k]["bWorse"] > c[k]["bBetter"] and c[k]["signTestP"] < args.alpha]
    if args.fail_if_worse and worse:
        print(f"B ({args.b}) is significantly worse than A ({args.a}) on: {', '.join(worse)}", file=sys.stderr)
        return 2
    return 0


def _sweep_emit(sw: dict, args: argparse.Namespace) -> None:
    js = team_sweep.render_json(sw)
    md = team_sweep.render_markdown(sw)
    if args.json:
        print(js, end="")
    elif args.md:
        print(md, end="")
    else:
        print(team_sweep.render_text(sw))
    if args.out:
        print(_write(args.out, js, args.apply), file=sys.stderr)
    if args.md_out:
        print(_write(args.md_out, md, args.apply), file=sys.stderr)


def cmd_team_sweep(args):
    tasks, name, digest = _team_load(args)
    team_runner.require_controls(tasks)
    try:
        sw = team_sweep.run_sweep(
            tasks,
            workers=args.worker or team_sweep.DEFAULT_WORKERS,
            reviewer=args.reviewer,
            sizes=args.size or team_sweep.SIZES,
            budgets=args.budget or team_sweep.DEFAULT_BUDGETS,
            seeds=args.seeds,
            alpha=args.alpha,
            task_set=name,
            task_set_sha256=digest,
        )
    except team_sweep.SweepError as exc:
        raise ValueError(str(exc)) from None
    _sweep_emit(sw, args)
    return 0


def _team_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--tasks", required=True)
    p.add_argument("--seeds", type=int, default=1)
    p.add_argument("--md", action="store_true", help="print the markdown report instead of text")
    p.add_argument("--md-out", help="also write the markdown report here (needs --apply)")
    _out_opts(p)


def _model_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--model", choices=["lookup", "command"], default="lookup")
    p.add_argument("--cmd", help="model command for --model command; prompt on stdin, answer on stdout")
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("--keep-home", action="store_true", help="do not isolate HOME for the model command")


def _out_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--json", action="store_true")
    p.add_argument("--out", help="also write the JSON report here (needs --apply)")
    p.add_argument("--apply", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="eval-bench", description="Score an agent-harness change against a fixed task set.")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("controls", help="run the red controls on a task set")
    p.add_argument("--tasks", required=True)
    _out_opts(p)
    p.set_defaults(func=cmd_controls)

    p = sub.add_parser("run", help="score one policy")
    p.add_argument("--tasks", required=True)
    p.add_argument("--policy", required=True)
    p.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    _model_opts(p)
    _out_opts(p)
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("ab", help="score policy A and policy B and compare them pairwise")
    p.add_argument("--tasks", required=True)
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    p.add_argument("--fail-if-worse", action="store_true")
    p.add_argument("--alpha", type=float, default=0.05)
    _model_opts(p)
    _out_opts(p)
    p.set_defaults(func=cmd_ab)

    p = sub.add_parser("compare", help="compare two saved run files")
    p.add_argument("run_a")
    p.add_argument("run_b")
    _out_opts(p)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("team-controls", help="run the red controls on a team task set")
    p.add_argument("--tasks", required=True)
    p.set_defaults(func=cmd_team_controls)

    p = sub.add_parser("team-run", help="run scripted team configurations (worker+reviewer) over a team task set")
    _team_opts(p)
    p.add_argument("--config", action="append", help="worker+reviewer, repeatable; default: the scripted set")
    p.set_defaults(func=cmd_team_run)

    p = sub.add_parser("team-compare", help="run two team configurations and compare them trial by trial")
    _team_opts(p)
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--fail-if-worse", action="store_true")
    p.add_argument("--alpha", type=float, default=0.05)
    p.set_defaults(func=cmd_team_compare)

    p = sub.add_parser("team-sweep", help="sweep team size (1 or 2 agents) and worker step budget; report where more stops paying")
    _team_opts(p)
    p.add_argument("--worker", action="append", help="scripted worker, repeatable; default: competent, flaky, trespass, liar")
    p.add_argument("--reviewer", default=team_sweep.DEFAULT_REVIEWER, help="scripted reviewer used at size 2 (default strict)")
    p.add_argument("--size", action="append", type=int, help="agents per team: 1 worker alone, 2 worker + reviewer; repeatable")
    p.add_argument("--budget", action="append", type=int, help="worker steps per task, repeatable; default 1 2 3 4 6 12")
    p.add_argument("--alpha", type=float, default=0.05)
    p.set_defaults(func=cmd_team_sweep)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ControlFailure as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    except Mismatch as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 4
    except (TaskFileError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
