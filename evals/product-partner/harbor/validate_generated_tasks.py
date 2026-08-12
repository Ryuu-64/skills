#!/usr/bin/env python3
from __future__ import annotations
import argparse,ast,hashlib,json,sys,tempfile,tomllib
from pathlib import Path
import yaml
REPO=Path(__file__).resolve().parents[3];SOURCE=REPO/"evals/product-partner/harbor/adapter/src";sys.path.insert(0,str(SOURCE))
from product_partner_harbor_adapter.adapter import ADJACENT,HARNESS,ProductPartnerHarborAdapter,manifest  # noqa:E402
CASES=REPO/"evals/product-partner/cases.yaml";CALIBRATION=REPO/"evals/product-partner/grader-calibration.yaml"
def digest(root:Path)->str:
    h=hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file() and "__pycache__" not in x.parts and x.suffix!=".pyc"):h.update(p.relative_to(root).as_posix().encode());h.update(b"\0");h.update(p.read_bytes());h.update(b"\0")
    return h.hexdigest()
def validate_generation(rows):
    with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
        ProductPartnerHarborAdapter(CASES,Path(a)).run(overwrite=True);ProductPartnerHarborAdapter(CASES,Path(b)).run(overwrite=True)
        if digest(Path(a))!=digest(Path(b)) or len(list(Path(a).iterdir()))!=len(rows):raise ValueError("generation parity failed")
def validate(tasks:Path,rows):
    by_id={c["id"]:c for c in rows}
    if len(by_id)!=len(rows) or sorted(by_id)!=sorted(p.name for p in tasks.iterdir() if p.is_dir()):raise ValueError("task ids differ")
    cal=yaml.safe_load(CALIBRATION.read_text(encoding="utf-8"))["cases"]
    if len(cal)!=8 or {r["human_label"] for r in cal}!={"pass","fail","unknown"}:raise ValueError("calibration differs")
    model_count=sum(a["grader"]=="model" for c in rows for a in c["expected"]["assertions"])
    if model_count*4!=20:raise ValueError("rubric control count differs")
    for case_id,case in by_id.items():
        task=tasks/case_id
        required=("case.yaml","instruction.md","task.toml","environment/Dockerfile","tests/Dockerfile","tests/reward.toml","tests/test.sh","tests/initial-state.json","tests/activation/checks.py")
        if missing:=(x for x in required if not (task/x).is_file()):
            missing=list(missing)
            if missing:raise ValueError(f"{task}: missing {missing}")
        tomllib.loads((task/"task.toml").read_text(encoding="utf-8"));tomllib.loads((task/"tests/reward.toml").read_text(encoding="utf-8"))
        for p in task.rglob("*.py"):ast.parse(p.read_text(encoding="utf-8"),filename=str(p))
        record=yaml.safe_load((task/"case.yaml").read_text(encoding="utf-8"))
        if record["assertions"]!=case["expected"]["assertions"] or record["activation"]!=case["expected"]["activation"]:raise ValueError(f"{task}: case differs")
        if (task/"instruction.md").read_text(encoding="utf-8")!=HARNESS+case["prompt"]+"\n":raise ValueError(f"{task}: prompt differs")
        if json.loads((task/"tests/initial-state.json").read_text())!=manifest(task/"environment/workspace"):raise ValueError(f"{task}: fixture differs")
        for skill in ("product-partner",*ADJACENT):
            if digest(task/f"environment/.agents/skills/{skill}")!=digest(REPO/skill):raise ValueError(f"{task}: {skill} differs")
        deterministic=[a for a in case["expected"]["assertions"] if a["grader"]=="deterministic"]
        optional_path=task/"tests/optional-programmatic-criteria.json"
        if deterministic and json.loads(optional_path.read_text())!=[a["id"] for a in deterministic]:raise ValueError(f"{task}: optional deterministic differs")
        model=[a for a in case["expected"]["assertions"] if a["grader"]=="model"];judge_path=task/"tests/semantic/judge.toml"
        if bool(model)!=judge_path.is_file():raise ValueError(f"{task}: judge presence differs")
        if model:
            judge=tomllib.loads(judge_path.read_text(encoding="utf-8"))
            if judge["judge"]["model"]!="deepseek-v4-pro" or any(not a["optional"] for a in judge["criterion"]):raise ValueError(f"{task}: grader or criticality differs")
            if [(a["id"],a["description"]) for a in judge["criterion"]]!=[(a["id"],a["statement"]) for a in model]:raise ValueError(f"{task}: model criteria differ")
def main()->int:
    parser=argparse.ArgumentParser();parser.add_argument("tasks_dir",type=Path);args=parser.parse_args();rows=yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"];validate_generation(rows);validate(args.tasks_dir,rows);print("validated 4 product-partner tasks, 8 assertions, 8 calibration fixtures, and 20 rubric controls");return 0
if __name__=="__main__":raise SystemExit(main())
