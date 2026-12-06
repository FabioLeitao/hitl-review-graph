"""CLI commands for review run and review resume."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from review_graph.graph import create_review_graph
from review_graph.state import Diff, ReviewState

# Default paths
DEFAULT_CHECKPOINT_DIR = Path.home() / ".hitl-checkpoints"
DEFAULT_REPORTS_DIR = Path.home() / ".hitl-reports"


def get_checkpoint_dir() -> Path:
    """Get checkpoint directory from env or default."""
    return Path(os.environ.get("HITL_CHECKPOINT_DIR", DEFAULT_CHECKPOINT_DIR))


def get_reports_dir() -> Path:
    """Get reports directory from env or default."""
    return Path(os.environ.get("HITL_REPORTS_DIR", DEFAULT_REPORTS_DIR))


def run_command(
    diff_path: str | None = None,
    thread_id: str | None = None,
    checkpoint_path: str | None = None,
    reports_path: str | None = None,
    human_decision: str | None = None,
) -> dict | None:
    """Execute the review command.

    Args:
        diff_path: Path to the diff file (required for first run).
        thread_id: Thread ID for checkpointing.
        checkpoint_path: Path to SQLite checkpoint database.
        reports_path: Path to directory for report files.
        human_decision: "approve" or "reject" to resume from human_gate.

    Returns:
        The final state dict on completion, or None if waiting at human_gate.
    """
    if not thread_id:
        raise ValueError("thread_id is required")

    # Initialize paths
    if checkpoint_path is None:
        checkpoint_path = str(get_checkpoint_dir() / "checkpoints.db")
        get_checkpoint_dir().mkdir(parents=True, exist_ok=True)

    if reports_path is None:
        reports_path = str(get_reports_dir())
        get_reports_dir().mkdir(parents=True, exist_ok=True)

    # Create graph with checkpointer
    with SqliteSaver.from_conn_string(checkpoint_path) as saver:
        graph = create_review_graph(checkpointer=saver)

        # Determine if this is a resume
        if human_decision is not None:
            # Resume using Command - the graph will look up the checkpoint
            result = graph.invoke(Command(resume=human_decision), config={"configurable": {"thread_id": thread_id}})
        else:
            # First run - need diff
            if not diff_path:
                raise ValueError("diff_path is required for initial run")

            diff_content = Path(diff_path).read_text()
            diff = Diff(content=diff_content)
            init_state = ReviewState(diff=diff, thread_id=thread_id)

            result = graph.invoke(init_state, config={"configurable": {"thread_id": thread_id}})

    # If this is an approve and we have a report, write it to file
    if human_decision == "approve" and result and result.get("report"):
        report_file = Path(reports_path) / f"{thread_id}.md"
        report_file.write_text(result["report"])

    return result


def load_checkpoint(thread_id: str, checkpoint_path: str) -> dict | None:
    """Load checkpoint state for a thread.

    Returns the state dict or None if not found.
    """
    db_path = Path(checkpoint_path) / "checkpoints.db"
    if not db_path.exists():
        return None

    with SqliteSaver.from_conn_string(str(db_path)) as saver:
        checkpoint = saver.get_tuple({"configurable": {"thread_id": thread_id}})
        if checkpoint and checkpoint.state:
            return checkpoint.state
    return None


__all__ = ["run_command", "load_checkpoint", "main"]


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(prog="review", description="HITL Review Graph CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run review")
    run_parser.add_argument("diff", help="Path to diff file")
    run_parser.add_argument("--thread", required=True, help="Thread ID")

    # Resume command
    resume_parser = subparsers.add_parser("resume", help="Resume review")
    resume_parser.add_argument("thread", help="Thread ID")
    resume_parser.add_argument("--approve", action="store_true", help="Approve the review")
    resume_parser.add_argument("--reject", action="store_true", help="Reject the review")

    args = parser.parse_args()

    if args.command == "run":
        result = run_command(diff_path=args.diff, thread_id=args.thread)

        if result is None:
            return 0

        if result.get("report"):
            pass

    elif args.command == "resume":
        if not args.approve and not args.reject:
            return 1

        decision = "approve" if args.approve else "reject"
        result = run_command(thread_id=args.thread, human_decision=decision)

        if result and result.get("report"):
            get_reports_dir()
        else:
            pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
