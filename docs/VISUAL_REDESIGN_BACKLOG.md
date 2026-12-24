# CartIQ — Visual Redesign & UX Refinement Backlog

> **Source**: Manual User Product & Design Review (`2026-12-23`) + Stage F1 Mobile UX Audit  
> **Reference Aesthetic**: Approved December 3 Blueprints (`Screenshot 2026-12-03 203710.pdf`, `Screenshot 2026-12-03 204752.pdf`)  
> **Mandatory Execution Gate**: Complete photography production for remaining `72` exhibition SKUs (`docs/STAGE_F3_BATCH_PLAN.md`, **after pilot contact sheet approval**) **BEFORE** executing the full storefront visual redesign (`Stage G`).

---

## 1. Positive Baseline to Preserve (Do Not Break)

- **Smart Bag Experience (`/cart/`, `/cart/swap/`, `/cart/overlay/`)**: User review explicitly approved the Smart Bag architecture and flow. Preserve:
  - Live compatibility reasoning & Default-Deny hardware warnings
  - Goal essential checklists & missing-essential detection
  - Customer item locks (`CartItem.locked`) & protected primary device logic
  - Inline Smart Swap same-category substitutions with atomic stale-fingerprint checks
  - Exact integer-paise 5-state budget classification (`no_budget`, `within_budget`, `near_limit`, `budget_reached`, `over_budget`)
  - Before/After Greedy optimization proposals with explicit Accept/Reject
  - Collectively affordable bundles & Pandas weighted ranking (`0.40C + 0.25P + 0.20B + 0.15R`)
- **Verified Backend Services & Constraints**: Zero rewrites of `compatibility.py`, `recommendation.py`, `optimization.py`, `advanced_optimization.py`, `analytics.py`, `smart_bag.py`, `canvas.py`, `imagery.py`, checkout atomic CAS transactions, or DB models (`0001`–`0004`). Preserve all `175+` automated tests, both isolated SQLite DBs, offline vendored libraries, and zero-React/Tailwind constraint.

---

## 2. Core Critique & Architectural Visual Direction

- **Observed Visual Defect**: Despite functional maturity and Stage F2 pilot photography (`8/8`), the overall theme still reads like a conventional Bootstrap / AI-generated SaaS template due to excessive rounded card-in-card boxing, noisy decorative pill badges, subtle UI gradients, and dashboard-like density. Attached Canvas previews also lack visual clarity and product dominance.
- **Approved Visual Direction (Dec 3 Blueprints)**:
  - **Industrial Minimalism (Nothing-inspired) + Studio Hardware Precision (Apple-grade)**: Alternating matte Obsidian canvas (`#090A0D`) and warm Architectural Porcelain (`#F4F5F7` / `#FFFFFF`) with sparse `24px` dot-grid texture.
  - **Floating Architectural Navigation**: Compact top rectangular navigation pill bar (`CartIQ` dot-matrix wordmark + hairline links + Smart Bag trigger + single primary action) replacing heavy full-bleed Bootstrap navbar tropes.
  - **De-Bootstrapped Surfaces**: Replace heavy shadows, gradient fills, nested bordered panels, and pill clutter with 1px architectural hairlines (`#E2E4E8` / `#23262E`), tight geometric/editorial typography paired with crisp `UPPERCASE` monospace technical indexes (`[01]`, `SKU`), tabular INR numbers, and full-bleed `#F2F3F5` seamless studio product framing (removing padded grey inner image boxes).
  - **System Consistency**: Standardize tokens, button silhouettes (`pill`/sharp hairline secondary vs solid monochrome primary), hover motion (`prefers-reduced-motion` safe), focus states (`:focus-visible`), and clean `/favicon.ico` loading (`0` 404 console noise).

---

## 3. Canvas Visual & Interaction Refinement Backlog (`/canvas/`)

Preserve existing stateless evaluation (`canvas.py`), lock behavior, undo/redo stack, draft isolation, and atomic **Apply Setup to Cart** pipeline; overhaul only the visual stage and UX ergonomics:

- **[CVS-01] Dominant Primary Anchor**: Render the selected primary device (e.g., laptop) cleanly as the visual focal hero node at center/top of the spatial stage instead of an identically sized stacked box.
- **[CVS-02] Prominent Product Photography in Attached Nodes**: Upgrade accessory node visuals from tiny `36–40px` icon thumbnails to crisp, generous `#F2F3F5` square/4:3 studio hardware frames (`>= 80–112px`) so users immediately recognize every connected mouse, hub, SSD, bag, charger, and headset visually.
- **[CVS-03] Improved Node Spatial Layout & Connection Routing**: Compute deterministic radial/tiered node anchors around the dominant primary device with smooth orthogonal or clean stepped SVG routing tracks so cards and connectors never collide, cross noisily, or look cramped.
- **[CVS-04] Anti-Overlap & Reduced Clutter**: Enforce minimum canvas spacing guarantees across accessory counts (`1` to `8+` items), condense repetitive per-node chrome into clean hover/selected reveals, and eliminate redundant status pills.
- **[CVS-05] Crystal-Clear Compatibility State Semantics**: Distinguish `compatible` (crisp subtle emerald hairline/check dot), `incompatible` (high-contrast red fracture line + alert badge), and `unknown` Default-Deny (amber dashed rail + explicit unverified state) clearly without confusing banner overload.
- **[CVS-06] Refined Selection-Based Inspector**: Clicking or keyboard-focusing any node highlights its connection trace and opens a structured single-focus inspector panel showing key specs, compatibility explanation, lock switch, quantity control, and compatible replacement swaps.
- **[CVS-07] Zoom, Fit-to-View & Workspace Controls**: Add smooth stage zoom (`-`, `+`, zoom `%`), pan/scroll boundaries, one-click `Fit to View` center reset, and Undo/Redo neatly positioned as compact canvas controls rather than wide top dropdown rows.
- **[CVS-08] Clean Shopper Interface (Telemetry Isolated)**: Keep mathematical formulas, searched node counts, and millisecond solver execution telemetry strictly out of the default visual layer (accessible cleanly inside expandable `Technical Details` / Engineering Lab toggles).
- **[CVS-09] Purpose-Built Mobile Interaction (`320–430px`)**: Collapse the multi-row Goal/Strategy/Algorithm/Preset selectors behind a compact mobile `Configure` sheet so the dominant Primary + attached nodes appear immediately above the fold; add category/brand quick pills and pagination/chunking inside the `Products` sheet (`80` exhibition items); pin mobile total/apply dock cleanly at bottom viewport (`padding-bottom` safe).

---

## 4. Smart Bag & Companion Workspace Refinement Backlog

Preserve all backend behavior (`smart_bag.py`, `cart.html`, `cart.js`, `goal_builder.html`):

- **[SB-01] Upgraded Product Presentation & De-Cluttering**: Use larger, higher-clarity product thumbnails (`64–72px` `#F2F3F5` square tiles) and remove stacked yellow/grey nested borders in favor of clean editorial hairline row dividers.
- **[SB-02] Typography & Financial Hierarchy**: Align product title, SKU monospace tag, compatibility status line, clear `Unit` vs `Line Total` labels (eliminating ambiguous duplicate figures on `qty=1` mobile cards), and tabular INR pricing cleanly.
- **[SB-03] Refined Budget Defense Bar**: Sleeker 5-state utilization indicator (`Within`, `Near Limit`, `Reached`, `Over Budget`, `No Budget`) with less boxed noise and crisp Remaining vs Over-Budget contrast.
- **[SB-04] Minimalist Recommendation & Bundle Cards**: Restyle `Compatible Additions` and `Curated Bundles` cards cleanly without redundant borders/badges; keep `View Breakdown` explainability modal concise and technical score breakdown tucked cleanly behind click.
- **[SB-05] Sticky Action Ergonomics & Mobile Fixes**: Move `#smart-bag-mobile-sticky` to a non-overlapping bottom dock matching desktop Checkout prominence; introduce compact accordions or horizontal scroll shelves on `< 576px` for recommendations & bundles so mobile checkout stays effortless.
- **[STD-01] Decision Studio (`goal_builder.html`) & Overlay Fixes**: Wrap/condense the 4th mobile tab (`Essential | Balanced | Performance | Matrix`) so it never clips off the right edge at `390px` (Stage F1 capture finding); match the floating rectangular overlay panel + backdrop scroll-lock cleanly on mobile.

---

## 5. Phased Execution Sequence (Strict Order)

| Phase | Gate / Prerequisite | Deliverable Scope | Hard Boundary |
|---|---|---|---|
| **Stage F3** | **Pilot Contact Sheet Visual Approval** (`docs/stage_f2_pilot_contact_sheet.png`) | Execute `8` controlled studio batches (`F3-B01..B08`, `72` remaining SKUs at native `1152x864` -> `card/thumb/hero.webp`), run `validate_assets --strict` to `80/80` (`100%`) | No storefront template overhaul during asset production |
| **Stage G1** | **80/80 Verified Product Imagery Complete** | Brand/Design token overhaul (`cartiq.css`, `base.html`, Dec 3 PDF floating navbar, dot-matrix identity, `/favicon.ico`, seamless `#F2F3F5` media framing) | Zero backend view/algorithm changes |
| **Stage G2** | **Stage G1 Verified** | CartIQ Canvas visual & interactive overhaul (`CVS-01..CVS-09`, desktop + independent mobile UX) | Preserve `canvas.py` API & atomic cart handoff |
| **Stage G3** | **Stage G2 Verified** | Smart Bag (`SB-01..SB-05`), Decision Studio (`STD-01`), Homepage editorial refinement, Catalogue/Detail, Checkout/Orders/Analytics/Minimal Auth alignment | Preserve Smart Bag logic, all 175+ tests, and offline capability |
| **Stage G4** | **All UI Passes Verified** | Cross-viewport audit (`1440/768/430/390/360/320px`), WCAG 2.1 AA contrast & keyboard focus verification, Exhibition & Academic offline Chrome E2E | Release readiness & viva documentation |
