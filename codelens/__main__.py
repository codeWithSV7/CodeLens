"""Run a local diff review without starting a server or saving history."""
import argparse
import json
import sys
from pathlib import Path

from .diff import ReviewError, LIMIT
from .review import review, markdown


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--diff", help="UTF-8 patch path, or - for stdin")
    group.add_argument("--pr", help="GitHub pull request URL")
    group.add_argument("--sample", action="store_true")
    parser.add_argument("--ai", action="store_true", help="Include local Ollama")
    parser.add_argument("--json", action="store_true", help="Print structured JSON")
    parser.add_argument("--fail-on-high", action="store_true")
    args = parser.parse_args()
    try:
        if args.diff:
            if args.diff == "-":
                data = sys.stdin.buffer.read(LIMIT+1)
            else:
                with open(args.diff, "rb") as f:
                    data = f.read(LIMIT+1)
            result = review("diff", data.decode("utf-8-sig"), "Local changes", args.ai)
        elif args.pr:
            result = review("github", args.pr, ai=args.ai)
        else:
            result = review(ai=args.ai)
    except (OSError, UnicodeError, ReviewError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write((json.dumps(result, indent=2) + "\n" if args.json else markdown(result)).encode())
    return int(args.fail_on_high and any(f["severity"] == "high" for f in result["findings"]))


if __name__ == "__main__":
    sys.exit(main())
