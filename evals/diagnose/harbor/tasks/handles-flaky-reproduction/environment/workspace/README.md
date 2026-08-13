# Flaky login fixture

`python login_repro.py --attempt 1` passes. Run attempts 1..40 to observe the
failure rate; attempts divisible by 20 simulate the race.