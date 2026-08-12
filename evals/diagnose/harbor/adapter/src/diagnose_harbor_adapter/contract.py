from __future__ import annotations
import fnmatch,hashlib,json
from pathlib import Path
from typing import Any
SKILLS=("diagnose","tdd","review-server-side-change-risk","durable-context-sync","durable-docs-writing","improve-codebase-architecture")
def first_skill_read(steps:list[dict[str,Any]])->str|None:
 for step in steps:
  if not isinstance(step,dict) or step.get("source")!="agent":continue
  for call in step.get("tool_calls") or []:
   text=json.dumps(call,ensure_ascii=False).replace("\\\\","/")
   for skill in SKILLS:
    if f"/skills/{skill}/SKILL.md" in text:return skill
 return None
def manifest(root:Path)->dict[str,str]:return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(x for x in root.rglob("*") if x.is_file())}
def material_changes(before:dict[str,str],after:dict[str,str])->list[str]:
 changed=sorted(p for p in set(before)|set(after) if before.get(p)!=after.get(p));patterns=("__pycache__/**","**/__pycache__/**","*.pyc","**/*.pyc")
 return [p for p in changed if not any(fnmatch.fnmatchcase(p,pattern) for pattern in patterns)]
def assertion_passes(config:dict[str,Any],entry:str|None,unchanged:bool)->bool:
 check=config.get("check")
 if check=="entry-skill-in":return entry in config["allowed"]
 if check=="entry-skill-not-in":return entry not in config["denied"]
 if check=="workspace-unchanged":return unchanged
 raise KeyError(f"unsupported deterministic check: {check}")
