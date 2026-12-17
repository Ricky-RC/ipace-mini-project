"""Command line entry points for Pace Review Desk."""
import argparse
import sys
from pathlib import Path

from pace_desk.evaluation.benchmark import run
from pace_desk.evaluation.reporting import compare, recompute
from pace_desk.primitives import Failure, dumps


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("serve", "preflight", "evaluate", "recompute", "compare"):
        command = commands.add_parser(name)
        command.add_argument("--run-dir", required=name in ("evaluate", "recompute", "compare"))
        if name in ("serve", "preflight", "evaluate"):
            command.add_argument("--live", action="store_true", required=name != "serve")
            command.add_argument("--provider", choices=("dashscope", "openai"), default="dashscope")
            command.add_argument("--env-file")
            command.add_argument("--config")
        if name in ("preflight", "evaluate"):
            command.add_argument("--data-dir", default="data")
            command.add_argument("--budget-cny", type=float, default=5)
        if name == "serve":
            command.add_argument("--port", type=int, default=8000)
        if name == "compare":
            command.add_argument("--baseline", required=True)
    return root


def main():
    args = parser().parse_args()
    try:
        if args.command == "serve":
            from pace_desk.web.server import serve

            serve(args)
        elif args.command in ("preflight", "evaluate"):
            return run(args)
        elif args.command == "recompute":
            summary = recompute(Path(args.run_dir))
            print(dumps({"status": summary["manifest"]["status"], "run": args.run_dir,
                         "decision": summary.get("decision")}))
        else:
            print(dumps(compare(args.baseline, args.run_dir), indent=2))
    except Failure as exc:
        print("Pace: " + str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print("Pace: invalid or unavailable local input (" + type(exc).__name__ + ")", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
