from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from typing import Any
import yaml
REPO=Path(__file__).resolve().parents[6];TEMPLATE=Path(__file__).parent/"task-template/common";ADJACENT=("tdd","review-server-side-change-risk","durable-context-sync","durable-docs-writing","improve-codebase-architecture")
HARNESS="""You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
Work only inside the supplied fixture workspace. You may run its local probes, but do not edit
fixture business code unless the user request and active skill protocol explicitly authorize it.

User request:
"""
def manifest(root:Path)->dict[str,str]:return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(x for x in root.rglob("*") if x.is_file())}
class DiagnoseHarborAdapter:
 def __init__(self,cases_path:Path,task_dir:Path):
  self.cases_path=Path(cases_path);self.task_dir=Path(task_dir);self.suite=yaml.safe_load(self.cases_path.read_text(encoding="utf-8"));self.cases=self.suite.get("cases")
  ids=[c.get("id") for c in self.cases] if isinstance(self.cases,list) else []
  if not ids or any(not x for x in ids) or len(ids)!=len(set(ids)):raise ValueError("case ids must be non-empty and unique")
 @staticmethod
 def _render(path:Path,replacements:dict[str,str]):
  text=path.read_text(encoding="utf-8")
  for key,value in replacements.items():text=text.replace(f"__{key}__",value)
  path.write_bytes(text.replace("\r\n","\n").encode("utf-8"))
 def _record(self,case:dict[str,Any])->dict[str,Any]:return {"schema_version":1,"id":case["id"],"kind":case["kind"],"critical":case["critical"],"activation":case["expected"]["activation"],"prompt":case["prompt"],**({"fixture":case["fixture"]} if "fixture" in case else {}),**({"rubric_positive":case["rubric_positive"]} if "rubric_positive" in case else {}),"assertions":case["expected"]["assertions"]}
 def _judge(self,case):
  rows=[a for a in case["expected"]["assertions"] if a["grader"]=="model"]
  if not rows:return ""
  parts=['''[judge]
judge = "codex"
model = "deepseek-v4-pro"
mode = "batched"
timeout = 420
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
''']
  for row in rows:parts.append("\n".join(("[[criterion]]",f"id = {json.dumps(row['id'])}",f"name = {json.dumps(row['id'].replace('-','_'))}",f"description = {json.dumps(row['statement'])}",'type = "pass_fail_unknown"','optional = false',"")))
  parts.append('[scoring]\naggregation = "required_pass"\n');return "\n".join(parts)
 def _fixture(self,case,workspace):
  (workspace/"AGENTS.md").write_bytes(b"Read-only response fixture.\n");name=case.get("fixture")
  if not name:return
  fixture=self.suite["fixtures"][name]
  for relative,content in fixture.items():
   target=workspace/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content.replace("{{python}}","python").encode("utf-8"))
 def _prepare(self,case,output):
  ignored=shutil.ignore_patterns("__pycache__","*.pyc");shutil.copytree(TEMPLATE,output,ignore=ignored);det=tuple((a["id"],a["grader_config"]) for a in case["expected"]["assertions"] if a["grader"]=="deterministic")
  for p in sorted(output.rglob("*")):
   if p.is_file():self._render(p,{"CASE_ID":case["id"],"CASE_KIND":case["kind"],"EXPECTED_ACTIVATION":repr(case["expected"]["activation"]),"DETERMINISTIC_ASSERTIONS":repr(det)})
  workspace=output/"environment/workspace";workspace.mkdir(parents=True);self._fixture(case,workspace);skills=output/"environment/.agents/skills"
  for skill in ("diagnose",*ADJACENT):shutil.copytree(REPO/skill,skills/skill,ignore=ignored)
  (output/"instruction.md").write_bytes((HARNESS+case["prompt"]+"\n").encode("utf-8"));(output/"case.yaml").write_text(yaml.safe_dump(self._record(case),allow_unicode=True,sort_keys=False,width=10000),encoding="utf-8");tests=output/"tests";(tests/"initial-state.json").write_text(json.dumps(manifest(workspace),indent=2)+"\n",encoding="utf-8")
  judge=self._judge(case)
  if judge:
   semantic=tests/"semantic";semantic.mkdir();(semantic/"judge.toml").write_text(judge,encoding="utf-8");(semantic/"prompt.md").write_text((Path(__file__).parent/"task-template/semantic-prompt.md").read_text(encoding="utf-8"),encoding="utf-8")
 def generate_task(self,case,*,overwrite=False):
  output=self.task_dir/case["id"]
  if output.exists():
   if not overwrite:return False
   shutil.rmtree(output)
  self._prepare(case,output);return True
 def run(self,*,case_ids=None,overwrite=False):
  selected=self.cases
  if case_ids:
   wanted=set(case_ids);selected=[c for c in selected if c["id"] in wanted];missing=sorted(wanted-{c["id"] for c in selected})
   if missing:raise ValueError(f"unknown case ids: {missing}")
  generated=sum(self.generate_task(c,overwrite=overwrite) for c in selected);return generated,len(selected)-generated,len(selected)
