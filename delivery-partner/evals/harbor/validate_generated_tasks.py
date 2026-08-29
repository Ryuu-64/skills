#!/usr/bin/env python3
from __future__ import annotations

import argparse, ast, hashlib, json, sys, tempfile, tomllib
from pathlib import Path
from typing import Any
import yaml
from harbor.models.task.task import Task

REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / "delivery-partner/evals/harbor/adapter/src"; sys.path.insert(0, str(SOURCE))
from delivery_partner_harbor_adapter.adapter import HARNESS_PREFIX, DeliveryPartnerHarborAdapter, tree_manifest, write_fixture  # noqa: E402
from delivery_partner_harbor_adapter.contract import DETERMINISTIC_ASSERTIONS  # noqa: E402

CASES = REPO / "delivery-partner/evals/cases.yaml"
CALIBRATION = REPO / "delivery-partner/evals/grader-calibration.yaml"

def digest(root: Path) -> str:
    h=hashlib.sha256()
    for path in sorted(
        candidate for candidate in root.rglob("*")
        if candidate.is_file() and "__pycache__" not in candidate.parts and candidate.suffix != ".pyc"
    ):
        h.update(path.relative_to(root).as_posix().encode()); h.update(b"\0"); h.update(path.read_bytes()); h.update(b"\0")
    return h.hexdigest()

def cases() -> list[dict[str, Any]]: return yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]

def expected_fixture() -> dict[str,str]:
    with tempfile.TemporaryDirectory() as temporary:
        root=Path(temporary); write_fixture(root); return tree_manifest(root)

def validate_generation(rows: list[dict[str,Any]]) -> None:
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        DeliveryPartnerHarborAdapter(CASES,Path(a)).run(overwrite=True); DeliveryPartnerHarborAdapter(CASES,Path(b)).run(overwrite=True)
        if digest(Path(a)) != digest(Path(b)): raise ValueError("adapter output is not deterministic")
        if len(list(Path(a).iterdir())) != len(rows): raise ValueError("task count differs")

def validate_calibration(rows: list[dict[str,Any]]) -> int:
    fixture=yaml.safe_load(CALIBRATION.read_text(encoding="utf-8")); controls=fixture.get("cases")
    if not isinstance(controls,list) or len(controls)!=5: raise ValueError("calibration must contain five controls")
    if {row["human_label"] for row in controls}!={"pass","fail","unknown"}: raise ValueError("calibration labels differ")
    model_count=0
    for case in rows:
        model=[row for row in case["expected"]["assertions"] if row["grader"]=="model"]
        model_count+=len(model)
        if model and not isinstance(case.get("rubric_positive"),str): raise ValueError(f"{case['id']}: missing rubric_positive")
    return model_count*4

def validate(tasks: Path, rows: list[dict[str,Any]]) -> None:
    by_id={row["id"]:row for row in rows}
    if len(by_id)!=len(rows) or sorted(by_id)!=sorted(path.name for path in tasks.iterdir() if path.is_dir()): raise ValueError("task ids differ")
    deterministic={a["id"] for c in rows for a in c["expected"]["assertions"] if a["grader"]=="deterministic"}
    if deterministic != DETERMINISTIC_ASSERTIONS: raise ValueError("deterministic contract ids differ")
    fixture=expected_fixture()
    for task in (tasks / case_id for case_id in sorted(by_id)):
        case=by_id[task.name]
        required=("case.yaml","environment/Dockerfile","tests/Dockerfile","tests/reward.toml","tests/initial-state.json","tests/activation/checks.py","tests/activation/contract.py","tests/activation/verifier.py")
        missing=[name for name in required if not (task/name).is_file()]
        if missing: raise ValueError(f"{task}: missing {missing}")
        if not Task.is_valid_dir(task): raise ValueError(f"{task}: Harbor task is invalid")
        tomllib.loads((task/"tests/reward.toml").read_text(encoding="utf-8"))
        for source in task.rglob("*.py"): ast.parse(source.read_text(encoding="utf-8"),filename=str(source))
        record=yaml.safe_load((task/"case.yaml").read_text(encoding="utf-8"))
        if record["assertions"] != case["expected"]["assertions"] or record["activation"] != case["expected"]["activation"] or record["required_reads"] != case["expected"].get("required_reads", []): raise ValueError(f"{task}: case contract differs")
        if (task/"instruction.md").read_text(encoding="utf-8") != HARNESS_PREFIX+case["prompt"]+"\n": raise ValueError(f"{task}: prompt differs")
        checks=(task/"tests/activation/checks.py").read_text(encoding="utf-8")
        expected_reads=repr(tuple(case["expected"].get("required_reads", [])))
        if f"REQUIRED_READS = {expected_reads}" not in checks or "rk.read_only_workspace" not in checks: raise ValueError(f"{task}: runner gates differ")
        if json.loads((task/"tests/initial-state.json").read_text(encoding="utf-8")) != fixture: raise ValueError(f"{task}: fixture differs")
        if tree_manifest(task/"environment/workspace") != fixture: raise ValueError(f"{task}: workspace fixture differs")
        if (task/"environment/.agents/skills").exists(): raise ValueError(f"{task}: embedded skill snapshots are forbidden")
        if "COPY .agents/skills" in (task/"environment/Dockerfile").read_text(encoding="utf-8"): raise ValueError(f"{task}: Dockerfile must not embed skill snapshots")
        model=[a for a in case["expected"]["assertions"] if a["grader"]=="model"]
        expected_optional=[a["id"] for a in case["expected"]["assertions"] if a["grader"]=="deterministic" and not a["critical"]]
        optional_path=task/"tests/optional-programmatic-criteria.json"
        if bool(expected_optional)!=optional_path.is_file() or (expected_optional and json.loads(optional_path.read_text(encoding="utf-8"))!=expected_optional): raise ValueError(f"{task}: optional deterministic criteria differ")
        judge_path=task/"tests/semantic/judge.toml"
        if bool(model)!=judge_path.is_file(): raise ValueError(f"{task}: judge presence differs")
        if model:
            judge=tomllib.loads(judge_path.read_text(encoding="utf-8")); actual=judge["criterion"]
            if [(a["id"],a["description"],not a["optional"]) for a in actual] != [(a["id"],a["statement"],a["critical"]) for a in model]: raise ValueError(f"{task}: model criteria differ")
            if judge["judge"]["model"] != "deepseek-v4-pro": raise ValueError(f"{task}: judge model differs")
            if judge["scoring"]["aggregation"] != "required_pass": raise ValueError(f"{task}: critical gate differs")

def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("tasks_dir",type=Path); args=parser.parse_args(); rows=cases()
    validate_generation(rows); preflight_count=validate_calibration(rows); validate(args.tasks_dir,rows)
    count=sum(len(c["expected"]["assertions"]) for c in rows); print(f"validated {len(rows)} delivery-partner tasks, {count} assertions, 5 calibration fixtures, and {preflight_count} rubric controls"); return 0

if __name__ == "__main__": raise SystemExit(main())
