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
