# CartIQ Archival Studio Masters (`assets/masters/`)

This directory stores uncompressed archival studio master renders prior to `.webp` downsampling into `shop/static/shop/img/catalog/<SKU>/`.

> **Actual vs Target Resolution Note**: The Stage F1 design spec originally targeted `>= 1600x1200`, while actual Nano Banana 4:3 studio generations produce native **`1152x864`** masters. In keeping with strict factual reporting, masters are archived at their true native **`1152x864`** PNG resolution and are **never artificially upscaled**.

## Expected Per-SKU Layout
```text
assets/masters/<SKU>/
├── master.png               # Uncompressed lossless studio master (1152x864 native 4:3 PNG)
└── prompt_provenance.json   # Prompt version, generator/photographer provenance, checksums & spec checklist
```

Refer to `docs/STAGE_F1_ASSET_PIPELINE.md`, `docs/STAGE_F3_BATCH_PLAN.md`, and `shop/static/shop/img/catalog/manifest.json`. Web templates and offline demo servers serve compressed `.webp` derivatives (`960x720` `card.webp`, `480x480` `thumb.webp`, native `1152x864` `hero.webp`) from `shop/static/shop/img/catalog/<SKU>/`.
