shell:
    nix develop

versions:
    nix develop --command bash -ec 'codex --version && claude --version'

update:
    nix develop --command node update-tools.mjs
    just versions
