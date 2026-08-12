#!/usr/bin/env python3
from __future__ import annotations
import argparse,os,shutil,subprocess,sys
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];ARTIFACTS=REPO/"evals/product-partner/artifacts/calibration";GENERATED=REPO/"evals/product-partner/artifacts/generated-tasks";SOURCE=REPO/"evals/product-partner/harbor/adapter/src";VALIDATOR=REPO/"evals/product-partner/harbor/validate_generated_tasks.py";JOB=REPO/"evals/product-partner/harbor/job.yaml"
def main()->int:
    parser=argparse.ArgumentParser();parser.add_argument("--docker",default="docker");parser.add_argument("--harbor",default="harbor");parser.add_argument("harbor_args",nargs=argparse.REMAINDER);args=parser.parse_args()
    if not os.environ.get("DEEPSEEK_API_KEY"):raise SystemExit("DEEPSEEK_API_KEY is required")
    ARTIFACTS.mkdir(parents=True,exist_ok=True);result=subprocess.run([args.docker,"run","--rm","--env","DEEPSEEK_API_KEY","--mount",f"type=bind,source={REPO},target=/repo,readonly","--mount",f"type=bind,source={ARTIFACTS},target=/artifacts","local/skills-harbor-rewardkit:0.1.7","python","/repo/evals/product-partner/harbor/calibration/run_rewardkit_calibration.py"],check=False)
    if result.returncode:return result.returncode
    shutil.rmtree(GENERATED,ignore_errors=True);environment=os.environ.copy();environment["PYTHONPATH"]=str(SOURCE);result=subprocess.run([sys.executable,"-m","product_partner_harbor_adapter.main","--output-dir",str(GENERATED)],env=environment,check=False)
    if result.returncode:return result.returncode
    harbor=shutil.which(args.harbor) or args.harbor;harbor_python=Path(harbor).with_name("python.exe" if os.name=="nt" else "python");result=subprocess.run([str(harbor_python),str(VALIDATOR),str(GENERATED)],check=False)
    if result.returncode:return result.returncode
    environment["PYTHONUTF8"]="1";extra=args.harbor_args[1:] if args.harbor_args[:1]==["--"] else args.harbor_args;return subprocess.run([str(harbor),"run","-c",str(JOB),*extra],env=environment,check=False).returncode
if __name__=="__main__":raise SystemExit(main())
