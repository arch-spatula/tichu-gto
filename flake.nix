{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { nixpkgs, ... }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs {
        inherit system;
        config.allowUnfreePredicate = pkg: nixpkgs.lib.getName pkg == "claude-code";
      };
      tools = builtins.fromJSON (builtins.readFile ./tools.json);
      tarball = tool: pkgs.fetchurl { inherit (tool) url hash; };
      codex = pkgs.stdenvNoCC.mkDerivation {
        pname = "codex";
        inherit (tools.codex) version;
        src = tarball tools.codex;
        dontFixup = true;
        installPhase = ''
          cp -r vendor/x86_64-unknown-linux-musl "$out"
        '';
      };
      claude = pkgs.claude-code.overrideAttrs (old: {
        inherit (tools.claude) version;
        src = tarball tools.claude;
        dontUnpack = false;
        installPhase = builtins.replaceStrings [ "unzstd -q $src -o" ] [ "cp claude" ] old.installPhase;
      });
    in {
      devShells.${system}.default = pkgs.mkShellNoCC {
        packages = [ codex claude pkgs.ripgrep pkgs.nodejs pkgs.python3 pkgs.bubblewrap ];
      };
    };
}
