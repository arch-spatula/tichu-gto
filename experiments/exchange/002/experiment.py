import sys
from pathlib import Path

from low import KeepLow, KeepMultiple, KeepSingle
from run import evaluate

if __name__ == "__main__":
    seeds = {"dev": range(3120000, 3122000), "holdout": range(3130000, 3138000)}
    split = sys.argv[1]
    evaluate(split, seeds[split], (KeepSingle, KeepMultiple, KeepLow), Path(__file__).with_name("low.py"))
