# CartIQ — Product Imagery & Asset Coverage Report

> Verified programmatically against `shop/services/imagery.py`, `datasets/expanded/products.csv`, `shop/management/commands/seed_demo.py`, and `shop/static/shop/img/`.

## 1. Executive Summary

- **Centralized Resolver**: `shop/services/imagery.py` (`Product.display_image_url` delegates here so Homepage, Catalogue, Product Detail, Cart / Smart Bag, Navbar Overlay, CartIQ Canvas, and Decision Studio resolve identical URLs).
- **Academic Dataset (15 SKUs)**: `5` bespoke SKU studio photographs (`L1`, `L2`, `M2`, `H1`, `S1`), `10` typed SVG hardware placeholders (`M1`, `M3`, `B1–B3`, `H2`, `S2–S3`, `CB1`, `NB1`). Previously unrelated photo reuse on homepage (`M1/M3`, `H2`, `S2/S3`) was removed.
- **Exhibition Dataset (80 SKUs)**: `0` bespoke studio product photographs generated yet; `80/80` SKUs resolve to verified typed SVG placeholders (`laptop.svg`, `mouse.svg`, `bag.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, `audio.svg`) with `0` missing static files and `0` unrelated photo assignments.
- **Total Static Files Under `shop/static/shop/img/`**: `21` files verified on disk (`5` SKU studio JPGs, `4` goal lifestyle JPGs, `1` hero JPG, `1` feature studio JPG, `10` SVG assets including `audio.svg`).

## 2. Resolution Precedence (`shop/services/imagery.py`)

1. `product.uploaded_image` (validated upload under `media/products/`, FR-16).
2. `product.image` explicit DB override.
3. `EXPLICIT_SKU_IMAGES` exact SKU match (`L1`, `L2`, `M2`, `H1`, `S1`).
4. Typed category / subtype SVG placeholder (`CATEGORY_SVG_FALLBACKS` + GaN charger detection in Accessories).

## 3. Verified Static Asset Files (`shop/static/shop/img/`)

- `shop/img/audio.svg`
- `shop/img/bag.svg`
- `shop/img/cable.svg`
- `shop/img/cartiq-logo.svg`
- `shop/img/charger.svg`
- `shop/img/feature/decision-studio-feature.jpg`
- `shop/img/goals/goal-coding.jpg`
- `shop/img/goals/goal-creative.jpg`
- `shop/img/goals/goal-gaming.jpg`
- `shop/img/goals/goal-office.jpg`
- `shop/img/hero-cinematic.jpg`
- `shop/img/hero-setup.svg`
- `shop/img/hub.svg`
- `shop/img/laptop.svg`
- `shop/img/mouse.svg`
- `shop/img/products/prod-connectall-hub.jpg`
- `shop/img/products/prod-ergoslide-mouse.jpg`
- `shop/img/products/prod-novabook-pro.jpg`
- `shop/img/products/prod-speeddrive-ssd.jpg`
- `shop/img/products/prod-swiftbook-air.jpg`
- `shop/img/storage.svg`

## 4. Academic Baseline Coverage (15 SKUs)

| SKU | Product Name | Category | Brand | Resolved URL | Asset Status | On Disk |
|---|---|---|---|---|---|---|
| `L1` | NovaBook Pro 15.6 USB-C | `laptops` | NovaBook | `/static/shop/img/products/prod-novabook-pro.jpg` | Real SKU Photo | Yes |
| `L2` | SwiftBook Air 13.3 Thunderbolt | `laptops` | SwiftBook | `/static/shop/img/products/prod-swiftbook-air.jpg` | Real SKU Photo | Yes |
| `M1` | BasicClick USB-A Mouse | `mice` | BasicClick | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| `M2` | ErgoSlide Wireless Mouse | `mice` | ErgoSlide | `/static/shop/img/products/prod-ergoslide-mouse.jpg` | Real SKU Photo | Yes |
| `M3` | ProTrack USB-C Mouse | `mice` | ProTrack | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| `B1` | SlimCarry 15.6 Bag | `bags-cases` | SlimCarry | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| `B2` | ProTech Backpack 15.6 | `bags-cases` | ProTech | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| `B3` | CompactCase 13.3 Sleeve | `bags-cases` | CompactCase | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| `H1` | ConnectAll USB-C Hub 7-in-1 | `hubs-adapters` | ConnectAll | `/static/shop/img/products/prod-connectall-hub.jpg` | Real SKU Photo | Yes |
| `H2` | ProConnect Thunderbolt Hub | `hubs-adapters` | ProConnect | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| `S1` | SpeedDrive USB-C SSD 512GB | `storage` | SpeedDrive | `/static/shop/img/products/prod-speeddrive-ssd.jpg` | Real SKU Photo | Yes |
| `S2` | PocketDrive USB-A HDD 1TB | `storage` | PocketDrive | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| `S3` | MicroSD Pro 128GB | `storage` | SpeedDrive | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| `CB1` | LightPath Lightning Cable 2m | `accessories` | LightPath | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| `NB1` | FastCharge USB-C Charger 65W | `accessories` | FastCharge | `/static/shop/img/charger.svg` | SVG Placeholder | Yes |

## 5. Expanded Exhibition Coverage (80 SKUs)

| # | SKU | Product Name | Category | Brand | Resolved URL | Asset Status | On Disk |
|---|---|---|---|---|---|---|---|
| 1 | `NV-LP01` | NOVA Core 14 Air USB-C | `laptops` | NOVA | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 2 | `NV-LP02` | NOVA Core 14 Pro TB4 | `laptops` | NOVA | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 3 | `NV-LP03` | NOVA Studio 15.6 Workstation | `laptops` | NOVA | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 4 | `NV-LP04` | NOVA Apex 16 Titanium | `laptops` | NOVA | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 5 | `NV-LP05` | NOVA Feather 13.3 Lite | `laptops` | NOVA | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 6 | `FG-LP01` | FORGE Strike 15.6 GTX | `laptops` | FORGE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 7 | `FG-LP02` | FORGE Vektor 16 OLED | `laptops` | FORGE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 8 | `FG-LP03` | FORGE Titan 17.3 Esports | `laptops` | FORGE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 9 | `FG-LP04` | FORGE Scout 14 Compact | `laptops` | FORGE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 10 | `FG-LP05` | FORGE Legacy 15.6 SE | `laptops` | FORGE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 11 | `AT-LP01` | ATELIER Canvas 14 OLED | `laptops` | ATELIER | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 12 | `AT-LP02` | ATELIER CineBook 16 Reference | `laptops` | ATELIER | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 13 | `AT-LP03` | ATELIER Slate 13.3 Field | `laptops` | ATELIER | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 14 | `AT-LP04` | ATELIER AirGap 15.6 Lab | `laptops` | ATELIER | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 15 | `PL-LP01` | PULSE StudyBook 15.6 | `laptops` | PULSE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 16 | `PL-LP02` | PULSE Flex 14 Campus | `laptops` | PULSE | `/static/shop/img/laptop.svg` | SVG Placeholder | Yes |
| 17 | `PL-MS01` | PULSE Click Wired USB-A | `mice` | PULSE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 18 | `PL-MS02` | PULSE Glide USB-C Wired | `mice` | PULSE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 19 | `PL-MS03` | PULSE Air 2.4GHz Wireless | `mice` | PULSE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 20 | `GL-MS01` | GLYPH Mono Compact BT | `mice` | GLYPH | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 21 | `GL-MS02` | GLYPH Track USB-C Precision | `mice` | GLYPH | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 22 | `GL-MS03` | GLYPH Sculpt Vertical Pro | `mice` | GLYPH | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 23 | `FG-MS01` | FORGE Fang 8K Wired USB-A | `mice` | FORGE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 24 | `FG-MS02` | FORGE Strafe Tri-Mode Esports | `mice` | FORGE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 25 | `FG-MS03` | FORGE Flick 2.4GHz Wireless | `mice` | FORGE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 26 | `FG-MS04` | FORGE Zero Pro Limited | `mice` | FORGE | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 27 | `AT-MS01` | ATELIER Dial Studio Mouse | `mice` | ATELIER | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 28 | `AT-MS02` | ATELIER CAD Wired USB-C | `mice` | ATELIER | `/static/shop/img/mouse.svg` | SVG Placeholder | Yes |
| 29 | `TR-BG01` | TERRA Shell 13.3 Molded Sleeve | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 30 | `TR-BG02` | TERRA Transit 14 Ballistic Sleeve | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 31 | `TR-BG03` | TERRA Commuter 15.6 Pack | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 32 | `TR-BG04` | TERRA Expedition 16 Pro Pack | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 33 | `TR-BG05` | TERRA Fortress 17.3 Gaming Vault | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 34 | `TR-BG06` | TERRA SlimLine 15.6 Brief | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 35 | `TR-BG07` | TERRA FieldVault 16 Camera Pack | `bags-cases` | TERRA | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 36 | `GL-BG01` | GLYPH Woven Sleeve 14 | `bags-cases` | GLYPH | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 37 | `GL-BG02` | GLYPH Folio Case 13.3 | `bags-cases` | GLYPH | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 38 | `PL-BG01` | PULSE Campus Backpack 15.6 | `bags-cases` | PULSE | `/static/shop/img/bag.svg` | SVG Placeholder | Yes |
| 39 | `PL-HB01` | PULSE 4-Port USB-A Mini Hub | `hubs-adapters` | PULSE | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 40 | `PL-HB02` | PULSE USB-C 4-Port Data Bridge | `hubs-adapters` | PULSE | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 41 | `VL-HB01` | VOLT Dock 6-in-1 HDMI Hub | `hubs-adapters` | VOLT | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 42 | `VL-HB02` | VOLT Gigabit Ethernet + 3xUSB-A | `hubs-adapters` | VOLT | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 43 | `VL-HB03` | VOLT Dual-4K Workstation Hub | `hubs-adapters` | VOLT | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 44 | `VL-HB04` | VOLT Apex 12 Thunderbolt 4 Dock | `hubs-adapters` | VOLT | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 45 | `VL-HB05` | VOLT Pocket VGA/HDMI Presentation | `hubs-adapters` | VOLT | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 46 | `AT-HB01` | ATELIER Calibrate TB4 Studio Dock | `hubs-adapters` | ATELIER | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 47 | `AT-HB02` | ATELIER Tether USB-C Pro Reader | `hubs-adapters` | ATELIER | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 48 | `AT-HB03` | ATELIER DualDisplay DP Adapter | `hubs-adapters` | ATELIER | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 49 | `AT-HB04` | ATELIER ColorDeck Gen2 Hub | `hubs-adapters` | ATELIER | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 50 | `GL-HB01` | GLYPH GlassHub 5-in-1 Compact | `hubs-adapters` | GLYPH | `/static/shop/img/hub.svg` | SVG Placeholder | Yes |
| 51 | `PL-ST01` | PULSE Pocket 1TB USB-A HDD | `storage` | PULSE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 52 | `PL-ST02` | PULSE FlashGo 256GB Dual Drive | `storage` | PULSE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 53 | `PL-ST03` | PULSE Card 128GB SDXC UHS-I | `storage` | PULSE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 54 | `FG-ST01` | FORGE Vault 1TB USB-C NVMe | `storage` | FORGE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 55 | `FG-ST02` | FORGE Nitro 2TB 20Gbps SSD | `storage` | FORGE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 56 | `FG-ST03` | FORGE RaidStick USB-A 512GB | `storage` | FORGE | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 57 | `AT-ST01` | ATELIER Scratch 1TB USB-C SSD | `storage` | ATELIER | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 58 | `AT-ST02` | ATELIER CineDrive 2TB TB4 SSD | `storage` | ATELIER | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 59 | `AT-ST03` | ATELIER MasterReel 4TB TB4 Array | `storage` | ATELIER | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 60 | `AT-ST04` | ATELIER ProCard 256GB SD UHS-II | `storage` | ATELIER | `/static/shop/img/storage.svg` | SVG Placeholder | Yes |
| 61 | `VL-AC01` | VOLT NanoGaN 45W USB-C Charger | `accessories` | VOLT | `/static/shop/img/charger.svg` | SVG Placeholder | Yes |
| 62 | `VL-AC02` | VOLT CubeGaN 65W PD Charger | `accessories` | VOLT | `/static/shop/img/charger.svg` | SVG Placeholder | Yes |
| 63 | `VL-AC03` | VOLT MatrixGaN 100W PD Charger | `accessories` | VOLT | `/static/shop/img/charger.svg` | SVG Placeholder | Yes |
| 64 | `VL-AC04` | VOLT TitanGaN 140W PD 3.1 Brick | `accessories` | VOLT | `/static/shop/img/charger.svg` | SVG Placeholder | Yes |
| 65 | `VL-AC05` | VOLT Aramid USB-C 240W Cable 2m | `accessories` | VOLT | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 66 | `VL-AC06` | VOLT Active TB4 Pro Cable 1m | `accessories` | VOLT | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 67 | `VL-AC07` | VOLT Legacy USB-A to USB-C Cable | `accessories` | VOLT | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 68 | `VL-AC08` | VOLT Legacy Lightning Charge Cord | `accessories` | VOLT | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 69 | `GL-AC01` | GLYPH Desk Stand Riser Alloy | `accessories` | GLYPH | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 70 | `GL-AC02` | GLYPH Unverified Experimental Dock | `accessories` | GLYPH | `/static/shop/img/cable.svg` | SVG Placeholder | Yes |
| 71 | `EC-AU01` | ECHO Pulse Buds USB-C DAC | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 72 | `EC-AU02` | ECHO Monitor 3.5mm Studio Cans | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 73 | `EC-AU03` | ECHO Nimbus BT 5.3 ANC Over-Ear | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 74 | `EC-AU04` | ECHO AirFeather Open-Fit BT | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 75 | `EC-AU05` | ECHO Clarity USB-C Desk Mic | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 76 | `EC-AU06` | ECHO Reference USB-C Monitor | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 77 | `EC-AU07` | ECHO DeskBar Dual Bluetooth/USB-C | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 78 | `EC-AU08` | ECHO Reference Balanced XLR Rig | `audio` | ECHO | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 79 | `FG-AU01` | FORGE Comms USB-A Gaming Headset | `audio` | FORGE | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
| 80 | `FG-AU02` | FORGE Sonar Dual-Wireless Headset | `audio` | FORGE | `/static/shop/img/audio.svg` | SVG Placeholder | Yes |
