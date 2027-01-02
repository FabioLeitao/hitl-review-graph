"""CLI commands for review run and review resume."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sqlite3
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from review_graph.graph import create_review_graph
from review_graph.model import Provider, load_provider
from review_graph.report import render_report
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


def reports_dir_path(reports_dir: str | None) -> Path:
    """Path of the reports dir, without creating anything."""
    return Path(reports_dir) if reports_dir is not None else get_reports_dir()


THREAD_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_thread_id(thread_id: str) -> None:
    """Validate thread_id format.

    Must match [A-Za-z0-9._-]+ and must not contain '..'.

    Raises:
        ValueError: If thread_id is invalid.
    """
    if not THREAD_ID_PATTERN.fullmatch(thread_id):
        raise ValueError(f"invalid thread_id: {thread_id!r} (allowed: A-Za-z0-9._-)")
    if ".." in thread_id:
        raise ValueError(f"invalid thread_id: {thread_id!r} (must not contain '..')")


def write_telemetry(reports_path: str, thread_id: str, telemetry: dict) -> None:
    """Write a telemetry event to the JSONL file for the thread."""
    reports_path_obj = Path(reports_path)
    reports_path_obj.mkdir(parents=True, exist_ok=True)
    telemetry_file = reports_path_obj / f"{thread_id}.jsonl"
    with telemetry_file.open("a+b") as f:
        # A line cut by an earlier failure stays isolated, and is ignored on reading.
        if f.seek(0, os.SEEK_END) > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")
        f.write((json.dumps(telemetry) + "\n").encode("utf-8"))


def read_diff(path: str) -> str:
    """Read the diff as strict UTF-8, turning each read error into a ``ValueError``."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ValueError(f"diff file not found: {path}") from None
    except IsADirectoryError:
        raise ValueError(f"diff is a directory: {path}") from None
    except UnicodeDecodeError:
        raise ValueError(f"diff is not valid UTF-8: {path}") from None
    except OSError:
        raise ValueError(f"cannot read diff: {path}") from None


def read_events(path: Path) -> tuple[list[dict], int]:
    """The valid JSON objects of a ``.jsonl``, in order, and how many lines were ignored.

    A line is ignored when it is not JSON or not an object; blank lines do not count.
    An ``OSError`` opening the file propagates: an unreadable file is never "empty".
    """
    events: list[dict] = []
    ignored = 0
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                ignored += 1
                continue
            if isinstance(value, dict):
                events.append(value)
            else:
                ignored += 1
    return events, ignored


TELEMETRY_SCHEMA = 1
MODEL_NODES = ("reviewer", "security", "adversarial")


def node_event(thread_id: str, node: str, model_spec: str | None, result: dict) -> dict:
    """Build the schema-1 node event: no evidence text, claim, prompt or raw response."""
    metrics = result["metrics"][node]
    return {
        "schema": TELEMETRY_SCHEMA,
        "event": "node",
        "thread_id": thread_id,
        "node": node,
        "model": model_spec,
        "attempts": metrics.get("attempts", 0),
        "latency_ms": metrics.get("latency_ms", 0),
        "tokens": metrics.get("tokens"),
        "result": result.get("decisions", {}).get(node, "inconclusive"),
        "reason": metrics.get("reason"),
        "served_model": metrics.get("served_model"),
        "response_shape": metrics.get("response_shape"),
        "response_len": metrics.get("response_len"),
        "kept": metrics.get("kept", 0),
        "dropped": metrics.get("dropped", 0),
        "reanchored": list(metrics.get("reanchored", [])),
        "dropped_findings": list(metrics.get("dropped_findings", [])),
        "mcp_tool_calls": list(metrics.get("mcp_tool_calls", [])),
    }


SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def validate_by(by: str | None) -> None:
    """``--by``: 1 to 200 characters, without control characters (U+0000-U+001F, U+007F)."""
    if by is not None and (not 1 <= len(by) <= 200 or CONTROL_CHARS.search(by)):
        raise ValueError("invalid --by")


def validate_sha(sha: str | None) -> None:
    """``--sha``: exactly 40 lowercase hex characters."""
    if sha is not None and not SHA_PATTERN.fullmatch(sha):
        raise ValueError("invalid --sha")


def redact_model_spec(model_spec: str | None) -> str | None:
    """Redact sensitive information from model specification for telemetry.

    For openai:// URLs, remove userinfo and query strings from the URL.
    For other specs (fake://, etc.), return only the scheme with a placeholder.
    """
    if not model_spec:
        return None

    if "://" not in model_spec:
        return model_spec

    from urllib.parse import urlparse

    try:
        parsed = urlparse(model_spec)
        # Remove userinfo (username:password@) from netloc
        safe_netloc = parsed.netloc.split("@")[-1] if "@" in parsed.netloc else parsed.netloc
        # Remove query string
        safe_path = parsed.path.rstrip("?") if parsed.path.endswith("?") else parsed.path

        # For fake:// and other local specs, redact the path entirely to avoid leaking paths
        if parsed.scheme == "fake":
            return "fake://<redacted>"

        redacted = f"{parsed.scheme}://{safe_netloc}{safe_path}"
        return redacted
    except Exception:
        # A spec that cannot be parsed may hold a credential: keep only the scheme
        return f"{model_spec.split('://', 1)[0]}://<redacted>"


ALLOWED_MSGPACK_MODULES = [("review_graph.state", "Diff"), ("review_graph.state", "Finding")]
type ThreadStatus = Literal["unknown", "waiting", "decided", "incomplete"]


def checkpoint_db_path(checkpoint_dir: str | None) -> Path:
    """Path of ``checkpoints.db``, without creating anything."""
    db_dir = Path(checkpoint_dir) if checkpoint_dir is not None else get_checkpoint_dir()
    return db_dir / "checkpoints.db"


@contextmanager
def open_saver(db: str) -> Iterator[SqliteSaver]:
    """Open the checkpoint saver with the explicit msgpack allowlist (ADR-011).

    The single opening point of the checkpoint; the connection is closed on failure too.
    Every ``sqlite3.Error``, from the connect or from the body of the ``with``, becomes
    ``ValueError("cannot use checkpoint <db>: ...")`` (ADR-018); other exceptions pass.
    Every new type stored in the graph state must enter ``ALLOWED_MSGPACK_MODULES``.
    """
    try:
        conn = sqlite3.connect(db, check_same_thread=False)
    except sqlite3.Error as exc:
        raise ValueError(f"cannot use checkpoint {db}: {exc}") from None
    try:
        yield SqliteSaver(
            conn, serde=JsonPlusSerializer(allowed_msgpack_modules=ALLOWED_MSGPACK_MODULES)
        )
    except sqlite3.Error as exc:
        raise ValueError(f"cannot use checkpoint {db}: {exc}") from None
    finally:
        conn.close()


type EvidenceStatus = Literal["none", "nodes", "verdict"]


def evidence_status(thread_id: str, reports_path: Path) -> EvidenceStatus:
    """What the reports dir holds for a thread (I4.6, ADR-014), without creating anything.

    none: neither ``<thread>.jsonl`` nor ``<thread>.md``; verdict: the ``.jsonl`` has a
    valid ``human_decision`` event; nodes: anything else. An unreadable ``.jsonl`` raises
    ``OSError`` and is never taken as "no verdict".
    """
    jsonl = reports_path / f"{thread_id}.jsonl"
    md = reports_path / f"{thread_id}.md"
    if jsonl.exists():
        events, _ignored = read_events(jsonl)
        if any(e.get("event") == "human_decision" for e in events):
            return "verdict"
        return "nodes"
    return "nodes" if md.exists() else "none"


def telemetry_complete(thread_id: str, reports_path: Path, metrics: dict) -> bool:
    """Whether every model node in ``metrics`` has a valid node line in the ``.jsonl``
    (I5.6, ADR-021), without creating anything.

    A node line has ``event`` equal to ``"node"`` or missing (before schema 1, as in
    ``stats``); invalid lines are ignored. An ``OSError`` opening the file propagates.
    """
    required = {node for node in MODEL_NODES if node in metrics}
    if not required:
        return True
    jsonl = reports_path / f"{thread_id}.jsonl"
    if not jsonl.exists():
        return False
    events, _ignored = read_events(jsonl)
    node_events = [e for e in events if e.get("event", "node") == "node"]
    return all(any(e.get("node") == node for e in node_events) for node in required)


def thread_state(thread_id: str, checkpoint_dir: str | None) -> tuple[ThreadStatus, dict]:
    """Where a thread stands and its checkpoint values, without creating anything.

    unknown: no checkpoint; waiting: paused at human_gate; decided: finished with a
    human decision (approve or reject); incomplete: anything else, such as a run
    interrupted between nodes.
    """
    db = checkpoint_db_path(checkpoint_dir)
    if not db.is_file():
        return "unknown", {}
    with open_saver(str(db)) as saver:
        snapshot = create_review_graph(checkpointer=saver).get_state(
            {"configurable": {"thread_id": thread_id}}
        )
    values = dict(snapshot.values or {})
    if not values:
        return "unknown", {}
    if snapshot.next == ("human_gate",):
        return "waiting", values
    if snapshot.next == () and values.get("human_decision") in ("approve", "reject"):
        return "decided", values
    return "incomplete", values


def thread_status(thread_id: str, checkpoint_dir: str | None) -> ThreadStatus:
    """Where a thread stands (see ``thread_state``), without creating anything."""
    return thread_state(thread_id, checkpoint_dir)[0]


def dir_usable(path: Path) -> bool:
    """Whether ``path`` can be used as a dir, without creating anything (ADR-018).

    An existing path must be a dir with write and search permission; a missing one needs
    its nearest existing ancestor to be such a dir.
    """
    for candidate in (path, *path.parents):
        if os.path.lexists(candidate):  # a dangling symlink exists and is no dir
            return candidate.is_dir() and os.access(candidate, os.W_OK | os.X_OK)
    return False


def ensure_writable_reports_dir(reports_path: Path) -> None:
    """Create the reports dir and check that it can be written to (I4.1, step 5)."""
    try:
        reports_path.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise ValueError(f"cannot write to reports dir: {reports_path}") from None
    if not reports_path.is_dir() or not os.access(reports_path, os.W_OK):
        raise ValueError(f"cannot write to reports dir: {reports_path}")


def write_report_file(reports_path: Path, thread_id: str, report: str) -> None:
    """Write ``<thread>.md`` through a temporary file in the same dir and ``os.replace``.

    The temporary is created with ``0o666`` so the ``.md`` gets the process umask, like
    the ``.jsonl`` (ADR-017), without touching the umask. It is removed if the write or
    the replace fails, so no partial ``.md`` and no ``.<thread>.md.*.tmp`` is left behind.
    """
    tmp = reports_path / f".{thread_id}.md.{secrets.token_hex(8)}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(report)
        os.replace(tmp, reports_path / f"{thread_id}.md")
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def write_evidence(
    reports_path: Path,
    thread_id: str,
    decision: str,
    report: str | None,
    by: str | None,
    sha: str | None,
    now: Callable[[], datetime],
) -> None:
    """The ``.md`` (on approve) and then the ``human_decision`` event (ADR-013).

    An ``OSError`` becomes a ``ValueError`` saying the same resume can be repeated.
    """
    try:
        if decision == "approve" and report:
            write_report_file(reports_path, thread_id, report)
        write_telemetry(
            str(reports_path),
            thread_id,
            {
                "schema": TELEMETRY_SCHEMA,
                "event": "human_decision",
                "thread_id": thread_id,
                "node": "human_gate",
                "decision": decision,
                "by": by,
                "sha": sha,
                "ts": now().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        )
    except OSError as exc:
        reason = exc.strerror or exc
        raise ValueError(
            f"cannot write evidence for thread {thread_id}: {reason}; "
            "repeat the same resume to record it"
        ) from None


def run_command(
    diff_path: str | None = None,
    thread_id: str | None = None,
    checkpoint_dir: str | None = None,
    reports_dir: str | None = None,
    human_decision: str | None = None,
    model: Provider | None = None,
    by: str | None = None,
    sha: str | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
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
    validate_by(by)
    validate_sha(sha)

    # One human decision per thread (ADR-012, ADR-014): the checkpoint and the evidence
    # in the reports dir are read before anything is created.
    reports_path = reports_dir_path(reports_dir)
    status, values = thread_state(thread_id, checkpoint_dir)
    evidence = evidence_status(thread_id, reports_path)
    recover = False
    if human_decision is None:
        if status != "unknown" or evidence != "none":
            raise ValueError(f"thread {thread_id} already exists")
    elif status == "unknown":
        raise ValueError(f"unknown thread: {thread_id}")
    elif status == "incomplete" or evidence == "verdict":
        raise ValueError(f"thread {thread_id} is not waiting at human_gate")
    elif status == "waiting" and not telemetry_complete(
        thread_id, reports_path, values.get("metrics", {})
    ):
        raise ValueError(
            f"thread {thread_id} has incomplete telemetry; use a new thread "
            f"(reports dir: {reports_path})"
            + ("" if evidence == "nodes" else "; or repeat with the --reports-dir of the run")
        )
    elif status == "decided":
        # The decision is already final in the checkpoint; only its evidence is missing
        # (ADR-013). It is recorded only for the same decision.
        decided = values["human_decision"]
        if human_decision != decided:
            raise ValueError(
                f"thread {thread_id} was decided as {decided}; "
                f"repeat with --{decided} to record the evidence"
            )
        recover = True

    # The diff is read before anything is created (I4.2, I4.7).
    diff_content: str | None = None
    if human_decision is None:
        if not diff_path:
            raise ValueError("diff_path is required for initial run")
        diff_content = read_diff(diff_path)

    # Both dirs are checked before either is created (I5.3, ADR-018).
    if not dir_usable(reports_path):
        raise ValueError(f"cannot write to reports dir: {reports_path}")
    checkpoint_path_dir = checkpoint_db_path(checkpoint_dir).parent
    if not dir_usable(checkpoint_path_dir):
        raise ValueError(f"cannot write to checkpoint dir: {checkpoint_path_dir}")

    ensure_writable_reports_dir(reports_path)

    if recover:
        decision = values["human_decision"]
        write_evidence(reports_path, thread_id, decision, values.get("report"), by, sha, now)
        sys.stderr.write(f"review: evidence recovered for thread {thread_id}\n")
        return values

    checkpoint_path = resolve_checkpoint_db(checkpoint_dir)

    # Create graph with checkpointer
    with open_saver(checkpoint_path) as saver:
        graph = create_review_graph(checkpointer=saver, model=model, diff_path=diff_path)

        # Determine if this is a resume
        if human_decision is not None:
            # Resume using Command: from here on the decision is final (ADR-013)
            result = graph.invoke(
                Command(resume=human_decision), config={"configurable": {"thread_id": thread_id}}
            )
        else:
            # First run: the diff was read above
            diff = Diff(content=cast(str, diff_content))
            init_state = ReviewState(diff=diff, thread_id=thread_id)

            result = graph.invoke(init_state, config={"configurable": {"thread_id": thread_id}})

            # Write one node event per model node that ran (schema 1, ADR-010)
            if result:
                model_spec = redact_model_spec(getattr(model, "spec", None) if model else None)
                try:
                    for node_name in MODEL_NODES:
                        if node_name in result.get("metrics", {}):
                            write_telemetry(
                                str(reports_path),
                                thread_id,
                                node_event(thread_id, node_name, model_spec, result),
                            )
                except OSError as exc:
                    reason = exc.strerror or exc
                    raise ValueError(
                        f"cannot write telemetry for thread {thread_id}: {reason}; use a new thread"
                    ) from None

    if human_decision is not None:
        write_evidence(
            reports_path,
            thread_id,
            human_decision,
            result.get("report") if result else None,
            by,
            sha,
            now,
        )

    return result


def show_command(thread_id: str, checkpoint_dir: str | None) -> str:
    """The report the approve would write, from the checkpoint, with control chars escaped.

    Reads only: no dir, database, ``.md`` or ``.jsonl`` is created or changed.
    """
    status, values = thread_state(thread_id, checkpoint_dir)
    if status == "unknown":
        raise ValueError(f"unknown thread: {thread_id}")
    report = render_report(
        values.get("findings", []),
        values["diff"],
        values.get("decisions", {}),
        values.get("metrics", {}),
    )
    return escape_control_chars(report)


# Explicit class, without unicodedata, so 3.12 and 3.13 agree (ADR-019): C0 but \n and
# \t, DEL and C1, soft hyphen, Arabic letter mark, zero-width and direction marks,
# line/paragraph separators and bidi embeddings, invisible operators, bidi isolates, BOM.
# ADR-024 adds the interlinear annotation anchors; ADR-027 completes the class with every
# code point Unicode 16 lists as Default_Ignorable_Code_Point.
SHOW_CONTROL_CHARS = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u00ad\u061c\u200b-\u200f\u2028-\u202e"
    r"\u2060-\u206f\ufe00-\ufe0f\ufeff\ufff0-\ufffb\u034f\u115f\u1160\u17b4\u17b5"
    r"\u180b-\u180f\u3164\uffa0\U0001bca0-\U0001bca3\U0001d173-\U0001d17a"
    r"\U000e0000-\U000e0fff]"
)


def _escape_char(match: re.Match[str]) -> str:
    code = ord(match.group())
    if code <= 0xFF:
        return f"\\x{code:02x}"
    return f"\\u{code:04x}" if code <= 0xFFFF else f"\\U{code:08x}"


def escape_control_chars(text: str) -> str:
    """Escape the ``SHOW_CONTROL_CHARS`` class: ``\\xNN`` up to U+00FF, ``\\uNNNN`` up to
    U+FFFF, ``\\UNNNNNNNN`` above."""
    return SHOW_CONTROL_CHARS.sub(_escape_char, text)


def load_checkpoint(thread_id: str, checkpoint_dir: str) -> dict[str, Any] | None:
    """Load checkpoint state for a thread.

    Returns the state dict or None if not found.
    """
    db_path = checkpoint_db_path(checkpoint_dir)
    if not db_path.is_file():
        return None

    with open_saver(str(db_path)) as saver:
        checkpoint = saver.get_tuple({"configurable": {"thread_id": thread_id}})
        if checkpoint:
            return cast(dict[str, Any], checkpoint.checkpoint)
    return None


__all__ = ["run_command", "load_checkpoint", "main"]


def main(argv: list[str] | None = None) -> int:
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
    resume_parser.add_argument("--by", help="Who decided (1-200 chars, no control chars)")
    resume_parser.add_argument("--sha", help="Full SHA of the reviewed commit (40 hex)")
    resume_parser.add_argument("--checkpoint-dir", help="Override checkpoint directory")
    resume_parser.add_argument("--reports-dir", help="Override reports directory")
    resume_parser.add_argument("--model", help="Model provider specification")

    # Show command
    show_parser = subparsers.add_parser("show", help="Show the report the approve would write")
    show_parser.add_argument("thread", help="Thread ID")
    show_parser.add_argument("--checkpoint-dir", help="Override checkpoint directory")

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show per-node latency and attempts")
    stats_parser.add_argument("thread", help="Thread ID")
    stats_parser.add_argument("--checkpoint-dir", help="Override checkpoint directory")
    stats_parser.add_argument("--reports-dir", help="Override reports directory")

    args = parser.parse_args(argv)

    # Validate thread_id for all commands that use it
    thread_id = getattr(args, "thread", None)
    if thread_id is not None:
        try:
            validate_thread_id(thread_id)
        except ValueError as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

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

            for node in MODEL_NODES:
                metrics = result.get("metrics", {}).get(node)
                if metrics:
                    status = result.get("decisions", {}).get(node, "inconclusive")
                    sys.stdout.write(
                        f"{node}: {status} attempts={metrics['attempts']} "
                        f"kept={metrics['kept']} dropped={metrics['dropped']}\n"
                    )
            sys.stdout.write(f"paused at human_gate: thread {args.thread}\n")
            return 0

        except (ValueError, OSError) as exc:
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
            validate_by(args.by)
            validate_sha(args.sha)
            model = load_provider(args.model) if args.model else None
            run_command(
                thread_id=args.thread,
                checkpoint_dir=args.checkpoint_dir,
                reports_dir=args.reports_dir,
                human_decision=decision,
                model=model,
                by=args.by,
                sha=args.sha,
            )

            return 0

        except (ValueError, OSError) as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

    elif args.command == "show":
        try:
            sys.stdout.write(show_command(args.thread, args.checkpoint_dir) + "\n")
            return 0
        except (ValueError, OSError) as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

    elif args.command == "stats":
        try:
            telemetry_file = reports_dir_path(args.reports_dir) / f"{args.thread}.jsonl"
            if not telemetry_file.exists():
                sys.stderr.write(f"review: no stats for thread {args.thread}\n")
                return 1

            all_events, ignored = read_events(telemetry_file)
            # Lines without "event" predate schema 1 and are node events.
            events = [e for e in all_events if e.get("event", "node") == "node"]
            if ignored:
                sys.stderr.write(
                    f"review: ignored {ignored} invalid line(s) in {telemetry_file.name}\n"
                )

            if not events:
                sys.stderr.write(f"review: no stats for thread {args.thread}\n")
                return 1

            # Print table header
            sys.stdout.write("node\tattempts\tlatency_ms\ttokens\tresult\n")
            for event in events:
                node = event.get("node", "")
                attempts = event.get("attempts", 0)
                latency_ms = event.get("latency_ms", 0)
                tokens = event.get("tokens")
                tokens_str = str(tokens) if tokens is not None else ""
                result = event.get("result", "")
                sys.stdout.write(f"{node}\t{attempts}\t{latency_ms}\t{tokens_str}\t{result}\n")

            return 0

        except OSError as exc:
            sys.stderr.write(f"review: {exc}\n")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
