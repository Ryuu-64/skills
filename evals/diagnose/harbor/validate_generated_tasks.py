#!/usr/bin/env python3
from __future__ import annotations
import argparse,ast,hashlib,json,sys,tempfile,tomllib
from pathlib import Path
import yaml
REPO=Path(__file__).resolve().parents[3];SOURCE=REPO/"evals/diagnose/harbor/adapter/src";sys.path.insert(0,str(SOURCE))
from diagnose_harbor_adapter.adapter import ADJACENT,HARNESS,DiagnoseHarborAdapter,manifest  # noqa:E402
CASES=REPO/"evals/diagnose/cases.yaml";CAL=REPO/"evals/diagnose/grader-calibration.yaml"
def digest(root:Path)->str:
 h=hashlib.sha256()
 for p in sorted(x for x in root.rglob("*") if x.is_file() and "__pycache__" not in x.parts and x.suffix!=".pyc"):h.update(p.relative_to(root).as_posix().encode());h.update(b"\0");h.update(p.read_bytes());h.update(b"\0")
 return h.hexdigest()
def expected_fixture(suite,case):
 with tempfile.TemporaryDirectory() as t:
  root=Path(t);(root/"AGENTS.md").write_bytes(b"Read-only response fixture.\n")
  if name:=case.get("fixture"):
   for relative,content in suite["fixtures"][name].items():target=root/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content.replace("{{python}}","python").encode("utf-8"))
  return manifest(root)
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("tasks_dir",type=Path);a=p.parse_args();suite=yaml.safe_load(CASES.read_text(encoding="utf-8"));rows=suite["cases"]
 with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
  DiagnoseHarborAdapter(CASES,Path(x)).run(overwrite=True);DiagnoseHarborAdapter(CASES,Path(y)).run(overwrite=True)
  if digest(Path(x))!=digest(Path(y)):raise ValueError("generation is not deterministic")
 by_id={c["id"]:c for c in rows}
 if sorted(by_id)!=sorted(q.name for q in a.tasks_dir.iterdir() if q.is_dir()):raise ValueError("task ids differ")
 calibration=yaml.safe_load(CAL.read_text(encoding="utf-8"))["cases"]
 if len(calibration)!=4 or {r["human_label"] for r in calibration}!={"pass","fail","unknown"}:raise ValueError("calibration differs")
 model_count=sum(x["grader"]=="model" for c in rows for x in c["expected"]["assertions"])
 if model_count*4!=48:raise ValueError("preflight count differs")
 for case_id,case in by_id.items():
  task=a.tasks_dir/case_id;required=("case.yaml","instruction.md","task.toml","environment/Dockerfile","tests/test.sh","tests/initial-state.json","tests/activation/checks.py")
  missing=[r for r in required if not (task/r).is_file()]
  if missing:raise ValueError(f"{task}: missing {missing}")
  tomllib.loads((task/"task.toml").read_text(encoding="utf-8"));tomllib.loads((task/"tests/reward.toml").read_text(encoding="utf-8"))
  for source in task.rglob("*.py"):ast.parse(source.read_text(encoding="utf-8"),filename=str(source))
  record=yaml.safe_load((task/"case.yaml").read_text(encoding="utf-8"))
  if record["assertions"]!=case["expected"]["assertions"] or record["activation"]!=case["expected"]["activation"]:raise ValueError(f"{task}: contract differs")
  if (task/"instruction.md").read_text(encoding="utf-8")!=HARNESS+case["prompt"]+"\n":raise ValueError(f"{task}: prompt differs")
  initial=json.loads((task/"tests/initial-state.json").read_text());expected=expected_fixture(suite,case)
  if initial!=expected or manifest(task/"environment/workspace")!=expected:raise ValueError(f"{task}: fixture differs")
  for skill in ("diagnose",*ADJACENT):
   if digest(task/f"environment/.agents/skills/{skill}")!=digest(REPO/skill):raise ValueError(f"{task}: {skill} differs")
  model=[x for x in case["expected"]["assertions"] if x["grader"]=="model"];judge=task/"tests/semantic/judge.toml"
  if bool(model)!=judge.is_file():raise ValueError(f"{task}: judge differs")
  if model:
   config=tomllib.loads(judge.read_text(encoding="utf-8"))
   if config["judge"]["model"]!="deepseek-v4-pro" or any(x["optional"] for x in config["criterion"]):raise ValueError(f"{task}: model gate differs")
   if [(x["id"],x["description"]) for x in config["criterion"]]!=[(x["id"],x["statement"]) for x in model]:raise ValueError(f"{task}: criteria differ")
 print("validated 7 diagnose tasks, 17 assertions, 4 calibration fixtures, and 48 rubric controls");return 0
if __name__=="__main__":raise SystemExit(main())
