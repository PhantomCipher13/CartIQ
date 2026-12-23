# CartIQ Archival Studio Masters (`assets/masters/`)

This directory stores full-resolution uncompressed source studio photographs (`>= 1600x1200 PNG`) and per-SKU generation/acquisition provenance prior to web downsampling into `shop/static/shop/img/catalog/<SKU>/`.

## Expected Per-SKU Layout
```text
assets/masters/<SKU>/
├── master.png               # Uncompressed master frame (1600x1200 or 2048x1536 PNG)
└── prompt_provenance.json   # Prompt version, model/photographer source, seed & spec checklist
```

Refer to `docs/STAGE_F1_ASSET_PIPELINE.md` and `shop/static/shop/img/catalog/manifest.json` before generating or importing assets. Web templates and offline demo servers serve compressed `.webp` assets from `shop/static/shop/img/catalog/<SKU>/`, not directly from this directory.
