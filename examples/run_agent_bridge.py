"""Start the authenticated HTTP tool bridge for external AI clients."""
from __future__ import annotations

import argparse
import os

from softframe.agent_bridge import serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Expose safe Softframe tools to an AI client")
    parser.add_argument("--host", default=os.environ.get("SOFTFRAME_BRIDGE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("SOFTFRAME_BRIDGE_PORT", "8765")))
    parser.add_argument("--workspace", default=os.environ.get("SOFTFRAME_WORKSPACE", "softframe-workspace"))
    parser.add_argument("--token", default=os.environ.get("SOFTFRAME_BRIDGE_TOKEN"))
    args = parser.parse_args()
    serve(args.host, args.port, args.workspace, args.token)


if __name__ == "__main__":
    main()
