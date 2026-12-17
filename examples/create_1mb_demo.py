"""Create a 24-second Softframe animation with an original synchronized score."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from softframe.audio import write_demo_score
from softframe.render import render


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="renders/softframe-1mb-demo")
    parser.add_argument("--duration", type=float, default=24.0)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--max-bytes", type=int, default=1_000_000)
    args = parser.parse_args()
    output = Path(args.output)
    score = write_demo_score(output / "original-score.wav", args.duration)
    result = render(output, args.duration, args.fps, True, score, args.max_bytes)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
