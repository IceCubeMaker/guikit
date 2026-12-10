# flake.nix
# guikit — the shared GTK3 widget/style library behind every GUI on this machine.
# Consumed by the NixOS config as a flake input (the source tree is what gets
# copied beside each app), and buildable/checkable on its own here.
{
  description = "guikit — one GTK3 widget/style library for every GUI program";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = nixpkgs.lib.genAttrs systems;

      mkPackage =
        pkgs:
        let
          inherit (pkgs) lib;
        in
        pkgs.runCommand "guikit-0.1.0"
          {
            meta = {
              description = "GTK3 widget/style library (guikit.py + _gk package, web layer + themes)";
              license = lib.licenses.mit;
              platforms = lib.platforms.linux;
            };
          }
          ''
            mkdir -p $out/share/guikit
            install -m644 ${self}/guikit.py ${self}/API.md ${self}/PATTERNS.md \
              ${self}/README.md ${self}/gallery.py ${self}/gen-api.py ${self}/template.py \
              $out/share/guikit/
            cp -r ${self}/_gk ${self}/web ${self}/themes $out/share/guikit/
          '';
    in
    {
      packages = forAllSystems (
        system:
        let
          pkg = mkPackage nixpkgs.legacyPackages.${system};
        in
        {
          default = pkg;
          guikit = pkg;
        }
      );

      # The suite stubs gi/cairo (tests/__init__.py), so it needs no GTK3 stack
      # and no display: it covers the pure helpers and the API.md drift check.
      checks = forAllSystems (system: {
        default =
          nixpkgs.legacyPackages.${system}.runCommand "guikit-tests"
            {
              nativeBuildInputs = [ nixpkgs.legacyPackages.${system}.python3 ];
            }
            ''
              cp -r ${self} src
              chmod -R u+w src
              cd src
              python3 -m unittest discover -s tests -t . -v
              touch $out
            '';
      });

      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          # For actually running `guikit-gallery` / a GUI: the real GTK3 stack,
          # which the stubbed test run does not need.
          default = pkgs.mkShell {
            packages = [
              (pkgs.python3.withPackages (ps: [
                ps.pygobject3
                ps.pycairo
                ps.pygments   # kit.code_block(lang=...)
                ps.pyxdg      # guikit.desktop_entry()
                ps.pillow     # kit.photo() EXIF orientation
                ps.python-barcode  # kit.barcode()
              ]))
            ];
            nativeBuildInputs = [
              pkgs.gobject-introspection
              pkgs.gtk3
              pkgs.pkg-config
              pkgs.librsvg pkgs.libheif pkgs.libavif pkgs.webp-pixbuf-loader  # extra GdkPixbuf loaders
              pkgs.graphviz  # kit.dot()
            ];
          };
        }
      );

      formatter = forAllSystems (system: nixpkgs.legacyPackages.${system}.nixfmt-rfc-style);
    };
}
