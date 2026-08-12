from pathlib import Path
import argparse
from .adapter import DiagnoseHarborAdapter
REPO=Path(__file__).resolve().parents[6]
def main()->int:
 p=argparse.ArgumentParser();p.add_argument("--cases",type=Path,default=REPO/"evals/diagnose/cases.yaml");p.add_argument("--output-dir",type=Path,required=True);p.add_argument("--case-id",action="append",default=[]);p.add_argument("--overwrite",action="store_true");a=p.parse_args();g,s,t=DiagnoseHarborAdapter(a.cases,a.output_dir).run(case_ids=a.case_id or None,overwrite=a.overwrite);print(f"generated={g} skipped={s} selected={t}");return 0
if __name__=="__main__":raise SystemExit(main())
