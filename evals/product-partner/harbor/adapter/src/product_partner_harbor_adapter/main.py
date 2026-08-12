from pathlib import Path
import argparse
from .adapter import ProductPartnerHarborAdapter
REPO=Path(__file__).resolve().parents[6]
def main()->int:
    parser=argparse.ArgumentParser();parser.add_argument("--cases",type=Path,default=REPO/"evals/product-partner/cases.yaml");parser.add_argument("--output-dir",type=Path,required=True);parser.add_argument("--case-id",action="append",default=[]);parser.add_argument("--overwrite",action="store_true");args=parser.parse_args()
    generated,skipped,total=ProductPartnerHarborAdapter(args.cases,args.output_dir).run(case_ids=args.case_id or None,overwrite=args.overwrite);print(f"generated={generated} skipped={skipped} selected={total}");return 0
if __name__=="__main__":raise SystemExit(main())
