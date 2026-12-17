# tichu-gto
티츄 장인이 되는 최적화 계산

## 개발 셸

x86_64 Linux에서 Flakes와 `nix-command`가 활성화된 Nix 및 `just`가 필요합니다.

- `just shell`로 개발 셸을 열고 `codex` 또는 `claude`를 실행합니다. 처음 사용할 때 각 서비스에 로그인하세요.
- `just versions`로 두 CLI의 버전을 확인합니다.
- `just update`로 npm의 최신 정식 버전과 해시를 `tools.json`에 기록하고 실행을 확인합니다. 열려 있는 셸에는 다시 진입해야 반영됩니다.

`flake.lock`은 nixpkgs 버전을 고정합니다. Claude Code에 한해 비자유 패키지 설치를 허용합니다.
