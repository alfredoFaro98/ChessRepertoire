# Board textures

The four SVG textures in this directory were authored for ChessTrainer.
They use SVG vector paths and local, deterministic `feTurbulence` filters;
no raster images, remote resources, fonts or third-party artwork are embedded.

- `wood-light.svg`: pale wood, base `#e8c99e`.
- `wood-dark.svg`: warm wood, base `#986b41`.
- `ice-light.svg`: pale mineral blue, base `#dce8ed`.
- `ice-dark.svg`: mineral blue, base `#86a7ba`.

All tiles are 256 × 256 SVGs. Noise is tileable (`stitchTiles="stitch"`).
Use the light/dark pair as square backgrounds above the matching solid colors.
