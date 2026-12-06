"""CLI commands for review run and review resume."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from review_graph.graph import create_review_graph
from review_graph.model import Provider, load_provider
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


def resolve_checkpoint_db(checkpoint_dir: str | None) -> str:
    """Resolve checkpoint directory to SQLite database file path."""
    if checkpoint_dir is not None:
        db_dir = Path(checkpoint_dir)
    else:
        db_dir = get_checkpoint_dir()
    db_dir.mkdir(parents=True, exist_ok=True)
    return str(db_dir / "checkpoints.db")


def resolve_reports_dir(reports_dir: str | None) -> str:
    """Resolve reports directory path."""
    if reports_dir is not None:
        reports_path = Path(reports_dir)
    else:
        reports_path = get_reports_dir()
    reports_path.mkdir(parents=True, exist_ok=True)
    return str(reports_path)


def run_command(
    diff_path: str | None = None,
    thread_id: str | None = None,
    checkpoint_dir: str | None = None,
    reports_dir: str | None = None,
    human_decision: str | None = None,
    model: Provider | None = None,
) -> dict | None:
    """Execute the review command.

    Args:
        diff_path: Path to the diff file (required for first run).
        thread_id: Thread ID for checkpointing.
        checkpoint_dir: Path to checkpoint directory (not file).
        reports_dir: Path to directory for report files.
        human_decision: "approve" or "reject" to resume from human_gate.

    Returns:
        The final state dict on completion, or None if waiting at human_gate.
    """
    if not thread_id:
        raise ValueError("thread_id is required")

    # Initialize paths
    checkpoint_path = resolve_checkpoint_db(checkpoint_dir)
    reports_path = resolve_reports_dir(reports_dir)

    # Create graph with checkpointer
    with SqliteSaver.from_conn_string(checkpoint_path) as saver:
        graph = create_review_graph(checkpointer=saver, model=model)

        # Determine if this is a resume
        if human_decision is not None:
            # Resume using Command - the graph will look up the checkpoint
            result = graph.invoke(Command(resume=human_decision), config={"configurable": {"thread_id": thread_id}})
        else:
            # First run - need diff
            if not diff_path:
                raise ValueError("diff_path is required for initial run")

            try:
                diff_content = Path(diff_path).read_text()
            except FileNotFoundError:
                raise ValueError(f"diff file not found: {diff_path}") from None

            diff = Diff(content=diff_content)
            init_state = ReviewState(diff=diff, thread_id=thread_id)

            result = graph.invoke(init_state, config={"configurable": {"thread_id": thread_id}})

    # If this is an approve and we have a report, write it to file
    if human_decision == "approve" and result and result.get("report"):
        report_file = Path(reports_path) / f"{thread_id}.md"
        report_file.write_text(result["report"])

    return result


def load_checkpoint(thread_id: str, checkpoint_dir: str) -> dict | None:
    """Load checkpoint state for a thread.

    Returns the state dict or None if not found.
    """
    checkpoint_path = resolve_checkpoint_db(checkpoint_dir)
    db_path = Path(checkpoint_path)
    if not db_path.exists():
        return None

    with SqliteSaver.from_conn_string(str(db_path)) as saver:
        checkpoint = saver.get_tuple({"configurable": {"thread_id": thread_id}})
        if checkpoint:
            return checkpoint.checkpoint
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
    run_parser.add_argument("--checkpoint-dir", help="Override checkpoint directory")
    run_parser.add_argument("--reports-dir", help="Override reports directory")
    run_parser.add_argument("--model", help="Model provider specification")

    # Resume command
    resume_parser = subparsers.add_parser("resume", help="Resume review")
    resume_parser.add_argument("thread", help="Thread ID")
    resume_parser.add_argument("--approve", action="store_true", help="Approve the review")
    resume_parser.add_argument("--reject", action="store_true", help="Reject the review")
    resume_parser.add_argument("--checkpoint-dir", help="Override checkpoint directory")
    resume_parser.add_argument("--reports-dir", help="Override reports directory")
    resume_parser.add_argument("--model", help="Model provider specification")

    args = parser.parse_args()

    if args.command == "run":
        try:
            model = load_provider(args.model) if args.model else None
            result = run_command(
                diff_path=args.diff,
                thread_id=args.thread,
                checkpoint_dir=args.checkpoint_dir,
                reports_dir=args.reports_dir,
                model=model,
            )

            if result is None:
                sys.stdout.write(f"paused at human_gate: thread {args.thread}\n")
                return 0

            for node in ("reviewer", "security", "adversarial"):
                metrics = result.get("metrics", {}).get(node)
                if metrics:
                    status = result.get("decisions", {}).get(node, "inconclusive")
                    sys.stdout.write(
                        f"{node}: {status} attempts={metrics['attempts']} "
                        f"kept={metrics['kept']} dropped={metrics['dropped']}\n"
                    )
            sys.stdout.write(f"paused at human_gate: thread {args.thread}\n")
            return 0

        except ValueError as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

    elif args.command == "resume":
        if args.approve and args.reject:
            sys.stderr.write("review: choose either --approve or --reject\n")
            return 1
        if not args.approve and not args.reject:
            sys.stderr.write("review: resume requires --approve or --reject\n")
            return 1

        decision = "approve" if args.approve else "reject"
        try:
            model = load_provider(args.model) if args.model else None
            if load_checkpoint(args.thread, args.checkpoint_dir) is None:
                sys.stderr.write(f"review: unknown thread: {args.thread}\n")
                return 1
            result = run_command(
                thread_id=args.thread,
                checkpoint_dir=args.checkpoint_dir,
                reports_dir=args.reports_dir,
                human_decision=decision,
                model=model,
            )

            return 0

        except ValueError as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
