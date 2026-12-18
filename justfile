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

match seed="42" bot="random":
    nix develop --command python3 -B -m src.runner {{quote(seed)}} {{quote(bot)}}

simulate unit="round" count="4" seed="0" workers="4" candidate="no-call" baseline="random":
    nix develop --command python3 -B -m src.simulation {{quote(unit)}} {{quote(count)}} {{quote(seed)}} {{quote(workers)}} {{quote(candidate)}} {{quote(baseline)}}

grand split="dev":
    nix develop --command python3 -B -m src.grand_eval {{quote(split)}}

benchmark-ranges:
    nix develop --command python3 -B -m src.range_benchmark

grand-loop-011:
    nix develop --command env PYTHONPATH=. python3 -B experiments/grand-ranges/011/run.py

research-install:
    bash automation/install.sh

research-status:
    systemctl --user show tichu-research.service -p ActiveState -p SubState -p UnitFileState
    git log -3 --oneline research/loop
    if test -f "$HOME/.local/state/tichu-gto/stopped"; then cat "$HOME/.local/state/tichu-gto/stopped"; fi

research-stop:
    systemctl --user disable --now tichu-research.service

research-start:
    if test -f "$HOME/.local/state/tichu-gto/stopped"; then mv "$HOME/.local/state/tichu-gto/stopped" "$HOME/.local/state/tichu-gto/previous-stop"; fi
    systemctl --user enable --now tichu-research.service

research-log:
    journalctl --user -u tichu-research.service -n 40 --no-pager
