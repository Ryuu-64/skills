#!/usr/bin/env python3
from __future__ import annotations
import argparse,os,shutil,subprocess,sys
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];ART=REPO/"evals/diagnose/artifacts/calibration";GEN=REPO/"evals/diagnose/artifacts/generated-tasks";SOURCE=REPO/"evals/diagnose/harbor/adapter/src";VALID=REPO/"evals/diagnose/harbor/validate_generated_tasks.py";JOB=REPO/"evals/diagnose/harbor/job.yaml"
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("--docker",default="docker");p.add_argument("--harbor",default="harbor");p.add_argument("harbor_args",nargs=argparse.REMAINDER);a=p.parse_args()
 if not os.environ.get("DEEPSEEK_API_KEY"):raise SystemExit("DEEPSEEK_API_KEY is required")
 ART.mkdir(parents=True,exist_ok=True);r=subprocess.run([a.docker,"run","--rm","--env","DEEPSEEK_API_KEY","--mount",f"type=bind,source={REPO},target=/repo,readonly","--mount",f"type=bind,source={ART},target=/artifacts","local/skills-harbor-rewardkit:0.1.7","python","/repo/evals/diagnose/harbor/calibration/run_rewardkit_calibration.py"],check=False)
 if r.returncode:return r.returncode
 shutil.rmtree(GEN,ignore_errors=True);env=os.environ.copy();env["PYTHONPATH"]=str(SOURCE);r=subprocess.run([sys.executable,"-m","diagnose_harbor_adapter.main","--output-dir",str(GEN)],env=env,check=False)
 if r.returncode:return r.returncode
 harbor=shutil.which(a.harbor) or a.harbor;hp=Path(harbor).with_name("python.exe" if os.name=="nt" else "python");r=subprocess.run([str(hp),str(VALID),str(GEN)],check=False)
 if r.returncode:return r.returncode
 env["PYTHONUTF8"]="1";extra=a.harbor_args[1:] if a.harbor_args[:1]==["--"] else a.harbor_args;return subprocess.run([str(harbor),"run","-c",str(JOB),*extra],env=env,check=False).returncode
if __name__=="__main__":raise SystemExit(main())
