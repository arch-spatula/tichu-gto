set -eu
state="$HOME/.local/state/tichu-gto"
unit="$HOME/.config/systemd/user/tichu-research.service"
mkdir -p -m 700 "$state" "$(dirname "$unit")"
if [ -e "$unit" ] || [ -e "$state/work" ]; then
    echo "기존 서비스 또는 연구 작업 트리가 있습니다." >&2
    exit 1
fi
git worktree add -b research/loop "$state/work" HEAD
install -m 600 automation/loop.py "$state/loop.py"
if [ -f AGENTS.md ]; then install -m 600 AGENTS.md "$state/AGENTS.md"; fi
install -m 600 automation/tichu-research.service "$unit"
systemctl --user daemon-reload
systemctl --user enable --now tichu-research.service
