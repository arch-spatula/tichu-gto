import sys
from pathlib import Path

from support import DogByDeclaration, DogLeft, DogPartner, KeepMiddle
from run import evaluate

if __name__ == "__main__":
    seeds = {"dev": range(3140000, 3143000), "holdout": range(3150000, 3160000)}
    split = sys.argv[1]
    bots = (KeepMiddle, DogPartner, DogLeft, DogByDeclaration)
    evaluate(split, seeds[split], bots, Path(__file__).with_name("support.py"))
