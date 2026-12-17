shell:
    nix develop

versions:
    nix develop --command bash -ec 'codex --version && claude --version'

update:
    nix develop --command node update-tools.mjs
    just versions

test:
    nix develop --command python3 -B -m unittest discover -s tests

smoke strategy="greedy":
    nix develop --command python3 -B -m src.evaluator smoke {{quote(strategy)}}

evaluate strategy="greedy":
    nix develop --command python3 -B -m src.evaluator evaluate {{quote(strategy)}}

holdout strategy="greedy":
    nix develop --command python3 -B -m src.evaluator holdout {{quote(strategy)}}

match seed="42":
    nix develop --command python3 -B -m src.runner {{quote(seed)}}

simulate unit="round" count="4" seed="0" workers="4":
    nix develop --command python3 -B -m src.simulation {{quote(unit)}} {{quote(count)}} {{quote(seed)}} {{quote(workers)}}
