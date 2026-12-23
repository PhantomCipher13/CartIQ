# CartIQ — Stage F1: Product Art Direction & Asset Production Pipeline

> **Status**: Production Architecture, Brand Visual Language, 8-SKU Pilot Prompt Suite, Reproducible Validator, & Mobile Audit Complete (`0` bulk generation quota consumed pending pilot approval).  
> **Creative References**: Approved Dec 3 Blueprints (`Screenshot 2026-12-03 203710.pdf`, `Screenshot 2026-12-03 204752.pdf`), `DESIGN_SYSTEM.md`, `ASSET_MANIFEST.md`, `datasets/expanded/products.csv`, `datasets/expanded/brands.csv`.

---

## 1. Visual Creative Direction & Studio Continuity

Synthesizing the Dec 3 blueprints (`#F4F5F7` sparse dotted porcelain light cards contrasted against `#090A0D` architectural obsidian framing, sharp precision-milled aluminum chamfers, honest technical glass/polymer layering, and Apple-grade diffused studio key lighting):

- **Shared Card Environment**: Seamless matte off-white studio cyclorama (`#F2F3F5` to `#E8EAEE` gradient sweep) with crisp neutral contact shadows directly beneath each product base; `15–20%` breathable margin on all sides so `4:3` cards (`object-fit: contain`) never clip ports or handles.
- **Lighting Standard**: Large soft overhead diffused rectangular softbox (`5400K` neutral daylight), cool `15°` silver grazing rim highlight along milled metal edges and cables, and deep controlled ambient fill (`0` harsh colored gel spill, `0` neon cyberpunk tint).
- **Industrial Purity**: Original CartIQ industrial silhouettes only. Zero real third-party brand logos (`Apple`, `Nothing`, `Logitech`, `Anker`, `Razer`, `Sony`), zero stock hands/people in catalog tiles, zero cartoonish vector renders.
- **Capability Audit**: `.venv` provides `Pillow 13.0.0`, `Django 5.2.19`, `Pandas 3.1.1`, `NumPy 2.4.6`; neither `google-genai`, `openai`, nor `diffusers` is installed locally. Antigravity host includes `image-generator` (Nano Banana), reserved exclusively behind explicit pilot batch approval.

---

## 2. Scalable SKU Asset Production Structure

```text
assets/
└── masters/                                  # Archival uncompressed studio sources (not served over web)
    └── <SKU>/
        ├── master.png                        # Archival studio master (actual native 1152x864 PNG; 1600x1200 aspirational target NOT artificially upscaled)
        └── prompt_provenance.json            # Exact prompt, spec tags, generator/photographer & synthetic license

shop/static/shop/img/
├── audio.svg, bag.svg, cable.svg, charger.svg,
│   hub.svg, laptop.svg, mouse.svg, storage.svg  # Non-photo fallback placeholders (excluded from photo %)
├── products/                                 # Legacy academic JPGs (L1, L2, M2, H1, S1)
└── catalog/                                  # Drop-in SKU-keyed optimized static asset store
    ├── manifest.json                         # Machine-readable registry for all 95 SKUs + 8 F3 batch queues
    └── <SKU>/                                # Automatically discovered by imagery.py (0 template edits / 0 DB resets)
        ├── card.webp                         # Catalogue & Home 4:3 card (960x720 WebP, <= 250 KB)
        ├── thumb.webp                        # Canvas, Smart Bag, Overlay, Studio 1:1 thumbnail (480x480 WebP, <= 90 KB)
        ├── hero.webp                         # Product Detail spotlight (native 1152x864 WebP <= 450 KB; downscaled/exact from master, zero upscaling)
        └── gallery/
            ├── 01.webp                       # Port / fastener macro (1200x900 WebP, <= 300 KB)
            └── 02.webp                       # Secondary ergonomic / open-interior view (1200x900 WebP, <= 300 KB)
```

### Centralized Resolver Integration (`shop/services/imagery.py` & `shop/models.py`)
`Product` exposes `display_image_url` (`variant='card'`), `thumb_image_url` (`variant='thumb'`), `hero_image_url` (`variant='hero'`), and `gallery_image_urls`. Resolution precedence per variant:
1. Validated Django upload (`product.uploaded_image`, FR-16)
2. Explicit DB override (`product.image`)
3. Auto-discovered `shop/static/shop/img/catalog/<SKU>/<variant>.*` (`card`, `thumb`, `hero`)
4. Legacy curated academic SKU photo (`EXPLICIT_SKU_IMAGES`: `L1`, `L2`, `M2`, `H1`, `S1`)
5. Hardware-typed vector SVG fallback (`CATEGORY_SVG_FALLBACKS` + GaN charger detection in Accessories)

**Zero-Edit Drop-In Guarantee**: Placing valid assets inside `shop/static/shop/img/catalog/<SKU>/` immediately updates Homepage, Catalogue, Product Detail (including interactive gallery strip), Smart Bag, Navbar Overlay, CartIQ Canvas, and Decision Studio without touching templates or resetting SQLite DBs.

---

## 3. Eight-Brand Visual Identity & Industrial Design System

| Brand | Identity Archetype | Primary Materials & Finishes | Silhouette & Surface Detailing | Differentiating Hardware Cues |
|---|---|---|---|---|
| **NOVA** | Architectural CNC Workstations | Bead-blasted anodized titanium grey (`#7B808A`), dark obsidian trackpad glass (`#14161A`), `0.5mm` machined silver chamfer lip | Razor-clean geometric unibody wedge, recessed flat hinge bar, high-contrast scissor keys | Precision rectangular port cutouts along lower chassis wall; subtle laser micro-icons |
| **GLYPH** | Translucent Modular Peripherals | Smoked tempered polycarbonate/glass (`#282C34` translucent), frosted porcelain polymer (`#ECEEF0`), sandblasted aluminum frame | Soft-cornered modular slabs exposing orderly PCB bus lines & monochrome dot-matrix index ticks | Exposed matte copper/silver shield layers + understated printed technical specs (`PD85`, `DPI`) |
| **FORGE** | Competitive Carbon Esports | Forged marbled matte carbon composite (`#1B1E23`), brushed gunmetal tungsten (`#4B5260`), PTFE low-friction glides | Faceted multi-plane split paddles, angular rear heatsink louvers, weight-reduction cutouts | Crisp mechanical crispness without childish rainbow RGB; micro-textured palm grip geometry |
| **TERRA** | Weather-Sealed Transit Protection | `1680D` Olive Ballistic Cordura (`#3B4339`) weave, charcoal TPE scuff base, internal EVA rigid structural ribs | Structured upright rectangular travel shell—flat face, crisp corner piping, flat exterior pocket seam | Matte black `AquaGuard` zip tracks & brushed gunmetal G-hook buckles (`13.3"` sleeve vs `17.3"` vault) |
| **PULSE** | Utilitarian Academic Essentials | Satin graphite matte ABS (`#31353C`) & textured charcoal elastomer trim | Friendly pill-chamfered everyday contours free of fragile glass or expensive milled seams | Durable strain-relief collars, honest cable thickness, clean high-contrast port collars |
| **ATELIER** | Tool-Grade Pro Creator Billet | Heavy brushed raw billet silver aluminum (`#C7CCD3`) with precision-milled vertical passive heatsink fins, smoked sapphire glass sliver | Thick rectangular monoblock slabs with deep CNC grooves & visible torx-free precision fit | Dedicated `UHS-II SD` card bays, dual-display bridges, subtle single-pixel white LED lock indicator |
| **VOLT** | Dense GaN & Shielded Power | Satin ceramic slate body (`#2C313A`), dark anodized brushed copper (`#B4693E`) port trim, aramid cross-weave cord + knurled sleeves | Vertical standing monolithic GaN cube prisms with crisp flat chamfers & folding AC prongs | Per-port wattage silkscreen (`C1 100W`, `TB4 240W`) matching CSV wattage/cable ratings |
| **ECHO** | Exposed Acoustic Reference Gear | Exposed sprung raw stainless-steel yokes, woven dark acoustic grille fabric (`#1B1E24`), matte black protein-leather cushions | Clean rounded-rectangle earcups suspended on slim twin metal slider rods (or compact acoustic cylindrical mics/soundbar) | Flush CNC rotary/slide ANC controls, `3.5mm` TRS vs inline CNC `USB-C DAC` plug fidelity |

---

## 4. Production-Ready Pilot Prompts (8 SKUs Across All 7 Categories & All 8 Brands)

> Shared baseline injected into all 8 runs: *"Commercial studio product photograph of original hardware on a seamless matte porcelain studio sweep (#F2F3F5) with soft overhead diffused 5400K key light, gentle cool rim speculars, sharp front-to-back f/11 focus, crisp grounded contact shadow, 4:3 horizontal composition with 18% breathing margin around hardware."*

### Pilot 1/8 — `NV-LP02` · NOVA Core 14 Pro TB4 (`NOVA` | `laptops`)
- **CSV Specs Verified**: `14.0"` matte display, `USB-C`, `Thunderbolt 4`, `USB-A`, `HDMI`, `3.5mm`, `65W PD`, `1.38 kg`.
- **Output Paths**: Master `assets/masters/NV-LP02/master.png` -> `shop/static/shop/img/catalog/NV-LP02/{card,thumb,hero}.webp`.
- **Prompt**: Open at 110° in three-quarter front-left orthographic perspective, `14.0-inch` CNC anodized grey titanium ultrabook (`NOVA Core 14 Pro TB4`). Flat precision-milled deck with razor `0.5mm` silver diamond-cut chamfer, matte black backlit scissor keyboard, flush dark obsidian glass trackpad, and anti-glare matte 16:10 thin-bezel screen displaying a clean monochrome architectural grid wallpaper. Left chassis edge clearly displays `2x USB-C Thunderbolt 4` ports and `1x full-size HDMI` port; right silhouette hint of `USB-A` and `3.5mm` jack. Studio `#F2F3F5` cyclorama, diffused top softbox, crisp metallic rim highlight, 4:3 aspect ratio.
- **Negative Constraints**: No Apple logo, no notch/macOS dock, no ThinkPad red nub, no glowing gaming RGB keyboard, no fingers/desk clutter, no cartoon/CGI plastic sheen, no floating ungrounded shadow.

### Pilot 2/8 — `PL-MS02` · PULSE Glide USB-C Wired (`PULSE` | `mice`)
- **CSV Specs Verified**: `USB-C wired`, `1600 DPI`, utilitarian satin graphite ABS + elastomer.
- **Output Paths**: Master `assets/masters/PL-MS02/master.png` -> `shop/static/shop/img/catalog/PL-MS02/{card,thumb,hero}.webp`.
- **Prompt**: Elevated 45° three-quarter product study of a compact ambidextrous office mouse in matte satin graphite ABS with soft charcoal elastomer side strips (`PULSE Glide USB-C Wired`), dark grey tactile rubber scroll wheel. Front nose cleanly trails a thin braided black cord in an organic S-arc ending visibly in a slim **USB Type-C male connector plug** resting flat in foreground on `#F2F3F5` porcelain studio surface. Diffused neutral studio key light, authentic mold parting line craftsmanship, 4:3 framing.
- **Negative Constraints**: No USB-A rectangular plug, no wireless receiver dongle, no gaming hexagon holes, no RGB stripes, no Logitech/Razer emblem.

### Pilot 3/8 — `FG-MS02` · FORGE Strafe Tri-Mode Esports (`FORGE` | `mice`)
- **CSV Specs Verified**: `49g` ultralight forged carbon chassis, `USB-C wireless` + cable/BT fallback, `26000 DPI`.
- **Output Paths**: Master `assets/masters/FG-MS02/master.png` -> `shop/static/shop/img/catalog/FG-MS02/{card,thumb,hero}.webp`.
- **Prompt**: Sharp low-angle 3/4 commercial hero photograph of an asymmetrical `49g` competitive esports mouse sculpted from matte marbled forged-carbon composite shell with angular split tungsten-slate primary triggers (`FORGE Strafe Tri-Mode Esports`), slim aluminum skeleton scroll wheel, subtle recessed front `USB-C` socket (unplugged, wireless mode), and a compact anodized tungsten cube `USB-C` wireless dongle resting slightly behind right rear on `#F2F3F5` porcelain studio sweep. Precision hard rim lighting tracing angular chamfer planes, subtle grey edge reflections, 4:3 framing.
- **Negative Constraints**: No bright red/green neon RGB LEDs, no USB-A sticky dongle, no generic glossy oval body, no visible third-party logo.

### Pilot 4/8 — `TR-BG04` · TERRA Expedition 16 Pro Pack (`TERRA` | `bags-cases`)
- **CSV Specs Verified**: Structured `24L` pack fitting up to `16.0"` laptops tightly, `1680D` Olive Ballistic Cordura + matte steel buckles + AquaGuard zippers.
- **Output Paths**: Master `assets/masters/TR-BG04/master.png` -> `shop/static/shop/img/catalog/TR-BG04/{card,thumb,hero}.webp`.
- **Prompt**: Standing 3/4 upright commercial packshot of a structured architectural `24L` laptop backpack tailored for `16-inch` workstations (`TERRA Expedition 16 Pro Pack`). Exterior fabricated from dense matte Olive-Slate `1680D` ballistic Cordura fabric texture reinforced by molded dark charcoal EVA side ribs, waterproof matte-black polyurethane coated `AquaGuard` vertical pocket zipper tracks, charcoal base boot, and one brushed gunmetal aluminum G-hook tension clasp cleanly seated flush against the silhouette. Crisp studio shadow on `#F2F3F5` sweep, 4:3 composition.
- **Negative Constraints**: No messy dangling nylon straps, no mountain camping patches, no glossy vinyl shine, no mannequin torso, no Bellroy/Peak Design emblem.

### Pilot 5/8 — `GL-HB01` · GLYPH GlassHub 5-in-1 Compact (`GLYPH` | `hubs-adapters`)
- **CSV Specs Verified**: Smoked aluminum & translucent deck, `5 ports` (`HDMI 4K`, `2x USB-A`, `USB-C PD 85W`, tethered `USB-C` host cable).
- **Output Paths**: Master `assets/masters/GL-HB01/master.png` -> `shop/static/shop/img/catalog/GL-HB01/{card,thumb,hero}.webp`.
- **Prompt**: Top-front 35° isometric commercial studio shot of a slim monolithic pocket multiport USB-C hub (`GLYPH GlassHub 5-in-1 Compact`) machined from frosted bead-blasted silver aluminum side walls topped with a flush translucent smoked grey glass deck revealing orderly matte charcoal internal shield foil traces and microscopic monochrome technical silkscreen lines (`05 / 85W PD / 4K60`). Front edge sharply depicts exact port layout: `1x full-size HDMI`, `2x USB-A`, and `1x USB-C PD input`, plus a short integrated matte braided **USB-C host whip cable** curving gracefully forward. `#F2F3F5` studio cyclorama, 4:3 framing.
- **Negative Constraints**: No extra SD card slot not in spec, no glowing blue power LED dome, no Apple/Nothing trademark words, no blurry render texture.

### Pilot 6/8 — `AT-ST02` · ATELIER CineDrive 2TB TB4 SSD (`ATELIER` | `storage`)
- **CSV Specs Verified**: `2000 GB` external SSD, `3200 MB/s`, requires `Thunderbolt 4` (`ATELIER` billet aluminum + passive cooling fins).
- **Output Paths**: Master `assets/masters/AT-ST02/master.png` -> `shop/static/shop/img/catalog/AT-ST02/{card,thumb,hero}.webp`.
- **Prompt**: Architectural diagonal flat-lay macro studio shot at 35° on `#F2F3F5` sweep of a rugged tool-grade external Thunderbolt 4 NVMe enclosure (`ATELIER CineDrive 2TB TB4 SSD`). Precision CNC-milled solid brushed silver billet aluminum housing featuring deep uniform linear vertical cooling fins across top face, flush smoked sapphire glass end trim with subtle `1.5mm` crisp white link indicator hairline, chamfered bevel showing etched tiny `TB4 / 40Gbps` mark beside one recessed `USB-C TB4` receptacle and short thick coaxial black braided pigtail cord lying flat nearby. Heavy realistic brushed metal grain under key softbox, 4:3 composition.
- **Negative Constraints**: No USB-A flash drive connector, no ribbed orange rubber LaCie bumper, no Samsung T7 silhouette, no CGI chrome mirror bloom.

### Pilot 7/8 — `VL-AC03` · VOLT MatrixGaN 100W PD Charger (`VOLT` | `accessories`)
- **CSV Specs Verified**: `Triple-port 100W GaN charger` (`USB-C`), ceramic slate housing & copper-trim port accents, folding AC prongs.
- **Output Paths**: Master `assets/masters/VL-AC03/master.png` -> `shop/static/shop/img/catalog/VL-AC03/{card,thumb,hero}.webp`.
- **Prompt**: Isometric 3/4 standing hero studio shot of an ultra-compact chamfered cubic `100W GaN` power adapter (`VOLT MatrixGaN 100W PD Charger`) finished in matte charcoal-slate ceramic polymer texture with subtle side knurled grip grooves. Front chamfered black fascia clearly showcases **three stacked USB-C PD outlets** individually framed in fine brushed anodized copper metal rings (`C1`, `C2`, `C3`), subtle debossed `100W GaN` marking near lower corner, and slim flush folding AC wall prongs partially tucked cleanly at rear silhouette. Porcelain `#F2F3F5` studio floor, crisp vertical shadow, 4:3 framing.
- **Negative Constraints**: No loose tangled cable attached unless staged separately, no USB-A rectangular port, no glowing green screen wattage readout, no Anker logo.

### Pilot 8/8 — `EC-AU03` · ECHO Nimbus BT 5.3 ANC Over-Ear (`ECHO` | `audio`)
- **CSV Specs Verified**: Hybrid ANC (`42 dB`), wireless `Bluetooth 5.3`, exposed sprung steel yokes, woven acoustic fabric & protein leather (`Anodized Ink`, `Raw Aluminum Silver`).
- **Output Paths**: Master `assets/masters/EC-AU03/master.png` -> `shop/static/shop/img/catalog/EC-AU03/{card,thumb,hero}.webp`.
- **Prompt**: Floating upright 3/4 profile commercial headphone shot centered above soft `#F2F3F5` cyclorama grounding shadow (`ECHO Nimbus BT 5.3 ANC Over-Ear`). Rounded-rectangle anodized dark ink (`#191C22`) acoustic outer earcups inset cleanly inside brushed raw aluminum oval outer gimbal rings, twin thin exposed sprung stainless-steel slider rods extending up into a taut dark graphite woven-fabric headband pad, plus soft matte black protein-leather memory foam ear cushions visible in partial turn; flush machined anodized toggle & tiny acoustic ANC mic grille along bottom cup edge, zero wire connected. 4:3 composition.
- **Negative Constraints**: No Sony WH-1000XM/AirPods Max silhouette copy, no transparent Nothing plastic dome, no cable plugged in, no headphone stand clutter.

---

## 5. Reproducible Asset Validator (`manage.py validate_assets`)

Implemented via [`shop/services/asset_validator.py`](../shop/services/asset_validator.py) and [`shop/management/commands/validate_assets.py`](../shop/management/commands/validate_assets.py):
- Parses `shop/static/shop/img/catalog/manifest.json`, `datasets/expanded/products.csv`, `assets/masters/`, and active DB products.
- Validates physical disk existence, zero external CDN URLs, Pillow raster verification (`verify()` + format/min-dims/max-KB caps), SHA-256 duplicate binary detection across different SKUs, and strictly separates real SKU photos from SVG placeholders.
- `--strict` exits non-zero until every active DB SKU has non-SVG studio photography.

---

## 6. Mobile Design Audit (`390px` Screenshot Inspection)

Inspected actual `390x844` captures (`stage_e_canvas_exhibition_mobile_canvas_390.png`, `stage_e_canvas_exhibition_mobile_products_390.png`, `stage_e_smart_bag_exhibition_mobile_390.png`, `stage_e_overlay_exhibition_mobile_390.png`, `stage_e_studio_exhibition_mobile_390.png`):

1. **Decision Studio `390px` (`stage_e_studio_exhibition_mobile_390.png`)**:
   - **Defect Found**: The 4-tab switcher (`Essential | Balanced | Performance | Table`) horizontally clips the 4th tab label (`Ta...`) against the right viewport border inside a horizontal flex bar! Needs wrapped `2x2` grid or compact pill labels (`Essential / Balanced / Performance / Matrix`) on `<= 430px`.
   - **Improvement for Redesign**: Collapse parameter controls once strategies render so the comparison card sits near the top of mobile fold.
2. **CartIQ Canvas `390px` (`_canvas_390`, `_products_390`, `_optimize_390`)**:
   - **What works**: Genuine 3-tab mobile workspace (`Products | Canvas | Optimize`) with bottom summary dock avoids naive 3-pane vertical stacking!
   - **Remaining Issues**: (a) The top toolbar (`Goal`, `Strategy`, `Algo`, `Preset`, `Load Cart`, `Undo/Redo`, `Reset`) stacks `7+` vertical rows above the canvas graph before users even see the Primary laptop node; move Goal/Algo/Preset into a compact collapsible mobile Drawer (`Configure`); (b) the `Products` tab dumps all `80` exhibition cards in a single giant linear scroll without brand pill bar or virtualized/paginated chunking; (c) sticky dock overlap should pin strictly at `bottom: 0` inside viewport with safe `padding-bottom` on containers.
3. **Smart Bag & Overlay `390px` (`stage_e_smart_bag_exhibition_mobile_390.png`, `_overlay_390.png`)**:
   - **What works**: Clean mobile card transform (`smart-bag-table` converts `<tr>` rows into cards without table horizontal overflow) and full-width mobile overlay trigger.
   - **Remaining Issues**: (a) Inside item cards, unit price and line subtotal render back-to-back without `Unit:` / `Subtotal:` labels, creating confusing duplicate `₹58,900` lines when `qty=1`; (b) `#smart-bag-mobile-sticky` top sticky bar overlaps the first product header slightly during mid-page sticky transitions—should dock cleanly at bottom (`position: fixed; bottom: 0`) matching Canvas dock pattern; (c) recommendations (`5` cards) + bundles (`3` cards) should use compact horizontal snap-scroll shelves or accordions on `< 576px`; (d) Overlay backdrop (`position: fixed; inset: 0`) should lock background scroll cleanly (`overscroll-behavior: contain`) across mobile viewports.
