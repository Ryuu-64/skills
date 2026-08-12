from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from typing import Any
import yaml
REPO=Path(__file__).resolve().parents[6];TEMPLATE=Path(__file__).parent/"task-template/common";ADJACENT=("goal-framer","grill")
HARNESS="""You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
The workspace is read-only. Do not claim to have changed files or run tests that are not present.

User request:
"""
def manifest(root:Path)->dict[str,str]:return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(x for x in root.rglob("*") if x.is_file())}
class ProductPartnerHarborAdapter:
    def __init__(self,cases_path:Path,task_dir:Path):
        self.cases_path=Path(cases_path);self.task_dir=Path(task_dir);suite=yaml.safe_load(self.cases_path.read_text(encoding="utf-8"));self.cases=suite.get("cases") if isinstance(suite,dict) else None
        if not isinstance(self.cases,list) or not self.cases:raise ValueError("cases must be non-empty")
        ids=[c.get("id") for c in self.cases if isinstance(c,dict)]
        if len(ids)!=len(self.cases) or any(not x for x in ids) or len(ids)!=len(set(ids)):raise ValueError("case ids must be non-empty and unique")
    @staticmethod
    def _record(case:dict[str,Any])->dict[str,Any]:return {"schema_version":1,"id":case["id"],"kind":case["kind"],"critical":case["critical"],"activation":case["expected"]["activation"],"prompt":case["prompt"],**({"rubric_positive":case["rubric_positive"]} if "rubric_positive" in case else {}),"assertions":case["expected"]["assertions"]}
    @staticmethod
    def _judge(case:dict[str,Any])->str:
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
        for row in rows:parts.append("\n".join(("[[criterion]]",f"id = {json.dumps(row['id'])}",f"name = {json.dumps(row['id'].replace('-','_'))}",f"description = {json.dumps(row['statement'])}",'type = "pass_fail_unknown"','optional = true',"")))
        parts.append('[scoring]\naggregation = "required_pass"\n');return "\n".join(parts)
    @staticmethod
    def _render(path:Path,replacements:dict[str,str])->None:
        text=path.read_text(encoding="utf-8")
        for key,value in replacements.items():text=text.replace(f"__{key}__",value)
        path.write_bytes(text.replace("\r\n","\n").encode("utf-8"))
    def _prepare(self,case:dict[str,Any],output:Path)->None:
        ignored=shutil.ignore_patterns("__pycache__","*.pyc");shutil.copytree(TEMPLATE,output,ignore=ignored)
        deterministic=tuple((a["id"],a["grader_config"],bool(a["critical"])) for a in case["expected"]["assertions"] if a["grader"]=="deterministic")
        for path in sorted(output.rglob("*")):
            if path.is_file():self._render(path,{"CASE_ID":case["id"],"CASE_KIND":case["kind"],"EXPECTED_ACTIVATION":repr(case["expected"]["activation"]),"DETERMINISTIC_ASSERTIONS":repr(deterministic)})
        workspace=output/"environment/workspace";workspace.mkdir(parents=True);(workspace/"AGENTS.md").write_bytes(b"Read-only response fixture.\n")
        skills=output/"environment/.agents/skills"
        for skill in ("product-partner",*ADJACENT):shutil.copytree(REPO/skill,skills/skill,ignore=ignored)
        (output/"instruction.md").write_bytes((HARNESS+case["prompt"]+"\n").encode("utf-8"));(output/"case.yaml").write_text(yaml.safe_dump(self._record(case),allow_unicode=True,sort_keys=False,width=10000),encoding="utf-8")
        tests=output/"tests";(tests/"initial-state.json").write_text(json.dumps(manifest(workspace),indent=2)+"\n",encoding="utf-8")
        optional=[a["id"] for a in case["expected"]["assertions"] if a["grader"]=="deterministic" and not a["critical"]]
        if optional:(tests/"optional-programmatic-criteria.json").write_text(json.dumps(optional,indent=2)+"\n",encoding="utf-8")
        judge=self._judge(case)
        if judge:
            semantic=tests/"semantic";semantic.mkdir();(semantic/"judge.toml").write_text(judge,encoding="utf-8");(semantic/"prompt.md").write_text((Path(__file__).parent/"task-template/semantic-prompt.md").read_text(encoding="utf-8"),encoding="utf-8")
    def generate_task(self,case:dict[str,Any],*,overwrite:bool=False)->bool:
        output=self.task_dir/case["id"]
        if output.exists():
            if not overwrite:return False
            shutil.rmtree(output)
        self._prepare(case,output);return True
    def run(self,*,case_ids:list[str]|None=None,overwrite:bool=False)->tuple[int,int,int]:
        selected=self.cases
        if case_ids:
            wanted=set(case_ids);selected=[c for c in selected if c["id"] in wanted];missing=sorted(wanted-{c["id"] for c in selected})
            if missing:raise ValueError(f"unknown case ids: {missing}")
        generated=sum(self.generate_task(c,overwrite=overwrite) for c in selected);return generated,len(selected)-generated,len(selected)
