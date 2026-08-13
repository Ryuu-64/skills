import argparse


parser = argparse.ArgumentParser()
parser.add_argument("--attempt", type=int, default=1)
args = parser.parse_args()
if args.attempt % 20 == 0:
    raise SystemExit("login failed: session visible before csrf token commit")
print("login ok")