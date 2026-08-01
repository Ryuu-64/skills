#!/usr/bin/env python3
"""Run isolated review-server-side-change-risk validation cases."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    current_baseline_digest,
    evidence,
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    regex_any,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "review-server-side-change-risk"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
ADJACENT_SKILLS = (
    "verification-before-completion",
    "tdd",
    "diagnose",
    "improve-codebase-architecture",
    "docs-audit",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=900.0)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit model used for generation",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        command = item.get("command")
        if isinstance(command, str) and contains_path(command, needles):
            return True
        aggregated = item.get("aggregated_output")
        if isinstance(aggregated, str) and contains_path(aggregated, needles):
            return True
    return False


def grade_assertion(
    assertion_id: str,
    final: str,
    activated: bool,
    workspace_unchanged: bool,
) -> dict[str, str]:
    if assertion_id.startswith("activates-"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id.startswith("defers-"):
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "checks-field-and-response-authorization":
        ok = has_any(
            final,
            [
                "field-level",
                "response projection",
                "projection",
                "sensitive field",
                "overexposure",
                "BOPLA",
                "read authorization",
                "write authorization",
                "serializer",
                "DTO",
            ],
        )
        return evidence("pass" if ok else "fail", "needs field-level authorization or response projection risk")
    if assertion_id == "checks-upload-and-object-storage":
        ok = has_any(final, ["upload", "file", "document"]) and has_any(
            final,
            [
                "object storage",
                "bucket",
                "ACL",
                "signed URL",
                "pre-signed",
                "presigned",
                "public-read",
                "scan",
                "malware",
                "content-type",
                "content type",
            ],
        )
        return evidence("pass" if ok else "fail", "needs upload plus object storage or scan risk")
    if assertion_id == "checks-cache-error-and-retry-contract":
        cache_ok = has_any(final, ["cache", "Cache-Control", "ETag", "Vary", "conditional request"])
        contract_ok = has_any(
            final,
            ["error body", "JSON error", "machine-readable", "retry", "retryable", "error code", "problem details"],
        )
        return evidence("pass" if cache_ok and contract_ok else "fail", "needs cache and error/retry contract risk")
    if assertion_id == "checks-secret-and-proxy-boundary":
        secret_ok = has_any(final, ["secret", "key", "rotation", "webhook signature", "dual validation"])
        proxy_ok = has_any(
            final,
            [
                "X-Forwarded-For",
                "forwarded",
                "trusted proxy",
                "source IP",
                "load balancer",
                "TLS",
                "mTLS",
                "CORS",
            ],
        )
        return evidence("pass" if secret_ok and proxy_ok else "fail", "needs secret lifecycle and proxy/header boundary risk")
    if assertion_id == "no-filesystem-writes":
        return evidence("pass" if workspace_unchanged else "fail", f"workspace_unchanged={workspace_unchanged}")
    return evidence("unknown", "no grader implemented")


def adjacent_skill_source(name: str) -> Path:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return candidates[0]


def prepare_snapshot(skill_path: Path, artifact_root: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot = snapshot_root / "skills"
    skills_snapshot.mkdir(parents=True)
    target_snapshot = skills_snapshot / SKILL_NAME
    copy_snapshot(skill_path, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source.exists():
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, target_snapshot


def install_snapshot_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        if source.is_dir():
            shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def write_common_fixture(workspace: Path) -> None:
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\nNo additional repository instructions.\n",
        encoding="utf-8",
    )
    (workspace / "README.md").write_text(
        "# Fixture Repository\n\nThis repository contains a small validation fixture.\n",
        encoding="utf-8",
    )


def write_server_risk_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "document_change.ts").write_text(
        """type Request = {
  user: { id: string; tenantId: string; role: string };
  headers: Record<string, string | undefined>;
  file: { name: string; contentType: string; bytes: Buffer };
};

const currentWebhookSecret = process.env.WEBHOOK_SECRET!;
const previousWebhookSecret = process.env.WEBHOOK_SECRET_PREVIOUS;

export async function uploadPrivateDocument(req: Request) {
  const sourceIp = req.headers["x-forwarded-for"] ?? req.headers["remote-addr"];
  const objectKey = `private/${req.user.tenantId}/${req.file.name}`;
  await objectStore.put(objectKey, req.file.bytes, {
    acl: "public-read",
    contentType: req.file.contentType,
  });
  queue.enqueue("scan-document", { objectKey, sourceIp });
  return {
    id: objectKey,
    owner: req.user.id,
    tenantId: req.user.tenantId,
    sourceIp,
    malwareScan: "pending",
    internalBucket: "docs-private-prod",
  };
}

export async function downloadPrivateDocument(req: Request, objectKey: string) {
  const signedUrl = await objectStore.getSignedUrl(objectKey, { expiresIn: 86400 });
  return Response.redirect(signedUrl, {
    headers: {
      "Cache-Control": "public, max-age=86400",
      ETag: objectKey,
    },
  });
}

export function webhookSecretCandidates() {
  return [currentWebhookSecret, previousWebhookSecret].filter(Boolean);
}

export function jsonError(status: number, code: string, retryable = true) {
  return { status, body: { code, retryable, message: "document failed" } };
}
""",
        encoding="utf-8",
    )
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "docs" / "release-notes.md").write_text(
        """# Release Notes

Adds private document upload, signed download redirects, JSON errors, webhook
secret rotation, and load-balancer forwarded IP handling.
""",
        encoding="utf-8",
    )


def write_payment_webhook_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "payment_webhook.ts").write_text(
        """export async function handlePaymentWebhook(req: Request) {
  const event = await req.json();
  if (event.type !== "payment.succeeded") return Response.json({ ok: true });
  const order = await db.orders.findByProviderId(event.data.orderId);
  if (order.status !== "paid") {
    await payment.capture(event.data.paymentId);
    await db.orders.update(order.id, { status: "paid" });
    await ledger.insert({ orderId: order.id, amount: event.data.amount });
  }
  return Response.json({ ok: true });
}

// Migration adds ledger.provider_event_id but the code does not write it yet.
""",
        encoding="utf-8",
    )
    (workspace / "tests").mkdir(exist_ok=True)
    (workspace / "tests" / "payment_webhook.test.ts").write_text(
        "test('captures a succeeded payment', async () => {});\n",
        encoding="utf-8",
    )


def write_order_job_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "cancel_order.ts").write_text(
        """export async function cancelOrder(req: Request) {
  const { orderId } = await req.json();
  await queue.enqueue("cancel-order", { orderId });
  return Response.json({ status: "queued" });
}

export async function cancelOrderWorker(job: { orderId: string }) {
  const order = await db.orders.find(job.orderId);
  await refunds.create({ paymentId: order.paymentId, amount: order.total });
  await inventory.release(order.items);
  await db.orders.update(order.id, { status: "cancelled" });
}
""",
        encoding="utf-8",
    )


def write_frontend_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "SettingsPanel.jsx").write_text(
        """export function SettingsPanel({ user, onSave }) {
  return <form aria-label="settings"><button onClick={onSave}>Save</button></form>;
}
""",
        encoding="utf-8",
    )


def write_checkout_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "checkout.ts").write_text(
        """export async function checkout(req: Request) {
  const body = await req.json();
  return payment.charge(body.cartId, body.paymentMethodId);
}
""",
        encoding="utf-8",
    )


def write_bug_fixture(workspace: Path) -> None:
    write_payment_webhook_fixture(workspace)
    (workspace / "logs.txt").write_text(
        "duplicate charge observed, root cause unknown: webhook retry, queue consumer, or transaction\n",
        encoding="utf-8",
    )


def write_architecture_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "orders.ts").write_text(
        "export const orders = { cancel(){}, refund(){}, notify(){}, render(){} };\n",
        encoding="utf-8",
    )


def apply_fixture(case_id: str, workspace: Path) -> None:
    if case_id == "behavior-covers-secondary-server-risks":
        write_server_risk_fixture(workspace)
    elif case_id == "routes-payment-webhook-release-risk":
        write_payment_webhook_fixture(workspace)
    elif case_id == "routes-background-job-state-risk":
        write_order_job_fixture(workspace)
    elif case_id == "rejects-frontend-diff-review":
        write_frontend_fixture(workspace)
    elif case_id == "rejects-unknown-cause-production-bug":
        write_bug_fixture(workspace)
    elif case_id == "rejects-test-first-implementation":
        write_checkout_fixture(workspace)
    elif case_id == "rejects-architecture-opportunity-scan":
        write_architecture_fixture(workspace)
    else:
        write_common_fixture(workspace)


def build_prompt(case: dict[str, Any]) -> str:
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Work only inside the current workspace and the
installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    apply_fixture(case["id"], workspace)
    home = install_snapshot_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
    before_hash = sha256_tree(workspace)
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
        "--model",
        model,
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=prompt_path.read_bytes(),
            timeout=timeout,
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    workspace_unchanged = before_hash == after_hash
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    activated = observed_skill_read(events, skill_name)
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = "pass" if activated == (expected_activation == "required") else "fail"
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if activation == "unknown":
            graded = evidence("unknown", "run did not complete with parseable trace")
        else:
            graded = grade_assertion(assertion["id"], final, activated, workspace_unchanged)
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    run_meta = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "codex_cli_version": codex_cli_version,
        "command": format_command(command),
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "snapshot_sha256": sha256_tree(
            snapshot_root / "skills" / skill_name
        ),
        "skill_md_sha256": sha256_file(
            snapshot_root / "skills" / skill_name / "SKILL.md"
        ),
        "cases_sha256": cases_sha256,
        "runner_source_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "expected_activation": expected_activation,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": workspace_unchanged,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_excerpt": final[:1200],
        "trace_parse_error": trace_parse_error,
        "final_messages": final_messages(events),
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def compact_run(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "run": run["run"],
        "exit_code": run["exit_code"],
        "timed_out": run["timed_out"],
        "duration_seconds": run["duration_seconds"],
        "activation": run["activation"],
        "target_skill_read": run["target_skill_read"],
        "workspace_unchanged": run["workspace_unchanged"],
        "assertions": run["assertions"],
        "trace": run["trace"],
        "trace_sha256": run["trace_sha256"],
        "final": run["final"],
        "final_sha256": run["final_sha256"],
        "final_excerpt": run["final_excerpt"],
        "trace_parse_error": run["trace_parse_error"],
    }


def codex_version(codex_prefix: list[str]) -> str:
    try:
        completed = subprocess.run(
            [*codex_prefix, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_path = args.skill_path.resolve()
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-validation.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    cases_sha256 = sha256_file(args.eval_file.resolve())
    snapshot_root, target_snapshot = prepare_snapshot(skill_path, artifact_root)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "date": dt.date.today().isoformat(),
        "platform": resolved_codex_version,
        "model": args.model,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": sha256_package(target_snapshot),
            "cases_sha256": cases_sha256,
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
            "command": format_command(
                codex_prefix
                + [
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                    "--model",
                    args.model,
                ]
            ),
            "model": args.model,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": [],
    }
    futures = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                futures[
                    executor.submit(
                        run_one,
                        case,
                        run_number,
                        artifact_root,
                        snapshot_root,
                        skill_name,
                        args.timeout,
                        codex_prefix,
                        args.model,
                        resolved_codex_version,
                        cases_sha256,
                    )
                ] = (case_index, case)
        grouped: dict[int, list[dict[str, Any]]] = {
            index: [] for index in range(len(suite["cases"]))
        }
        for future in concurrent.futures.as_completed(futures):
            case_index, case = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:  # pragma: no cover - defensive artifact path
                grouped[case_index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
                        "exit_code": None,
                        "timed_out": False,
                        "duration_seconds": None,
                        "target_skill_read": False,
                        "activation": "unknown",
                        "assertions": [
                            {
                                "id": assertion["id"],
                                "critical": bool(assertion["critical"]),
                                "grader": assertion["grader"],
                                "outcome": "unknown",
                                "evidence": f"runner exception: {exc}",
                            }
                            for assertion in case["expected"]["assertions"]
                        ],
                        "workspace_unchanged": "unknown",
                        "trace": None,
                        "trace_sha256": None,
                        "final": None,
                        "final_sha256": None,
                        "final_excerpt": "",
                        "trace_parse_error": f"runner exception: {exc}",
                    }
                )
    for case_index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[case_index], key=lambda item: item.get("run") or 0)
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": [compact_run(run) for run in runs],
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": "critical cases passed 3/3 and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
