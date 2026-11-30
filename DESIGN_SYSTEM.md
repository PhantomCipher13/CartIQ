# CartIQ — Design System & UI Specification

> **Brand Positioning**: *CartIQ — Buy smarter. Not just more.*  
> **Aesthetic Archetype**: Premium Electronics Marketplace meets Modern Analytical Intelligence Software.

---

## 1. Design Principles

1. **Information Hierarchy over Decoration**:
   Visual styling must clarify hardware relationships, budget boundaries, and optimization trade-offs, never obscure them with decorative fluff.
2. **Transparent Explainability**:
   Every score ($S$), recommendation reason, and algorithm status must be directly visible, legible, and color-coded according to semantic meaning.
3. **Restrained, Purposeful Micro-Interactions**:
   Transitions and micro-elevations exist to confirm user intent (locking, updating quantities, expanding trade-offs) without delaying checkout or page navigation.
4. **Universal Accessibility (WCAG 2.1 AA)**:
   All text maintains $\ge 4.5:1$ contrast against backgrounds. Every interactive control has visible keyboard focus outlines (`:focus-visible`), explicit form labels, and respects `prefers-reduced-motion`.

---

## 2. Design Tokens & CSS Custom Properties

### 2.1. Color Palette

| Token | Value | Semantic Role |
|---|---|---|
| `--color-graphite-900` | `#0F172A` | Primary heading & high-emphasis text |
| `--color-graphite-800` | `#1E293B` | Dark surface accents & navbar brand |
| `--color-graphite-700` | `#334155` | Secondary text & dark borders |
| `--color-canvas` | `#F8FAFC` | Main application background |
| `--color-surface` | `#FFFFFF` | Card & modal background |
| `--color-surface-muted`| `#F1F5F9` | Table headers & disabled backgrounds |
| `--color-border` | `#E2E8F0` | Default card & input borders |
| `--color-border-subtle`| `#EDF2F7` | Inner divider lines |
| `--color-accent` | `#6366F1` | Primary Intelligence Indigo accent |
| `--color-accent-hover` | `#4F46E5` | Active/Hover Indigo accent |
| `--color-accent-soft` | `#EEF2FF` | Accent badges & highlighted table rows |
| `--color-success` | `#059669` | Budget healthy, compatible, confirmed order |
| `--color-success-soft`| `#ECFDF5` | Success notification & verified badge tint |
| `--color-warning` | `#D97706` | Approaching budget ceiling (80–100%), low stock |
| `--color-warning-soft`| `#FFFBEB` | Warning banners & locked item highlights |
| `--color-danger` | `#DC2626` | Over-budget alert (>100%), incompatible, out of stock |
| `--color-danger-soft` | `#FEF2F2` | Danger notification tint |

### 2.2. Typography

- **Font Family**: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif.
- **Code / Numeric Family**: ui-monospace, "SF Mono", Menlo, Consolas, monospace.
- **Letter Spacing**: Headings use `-0.02em` tracking for a tight, modern feel.
- **Tabular Figures**: Monetary amounts use `font-variant-numeric: tabular-nums` to ensure exact column alignment.

### 2.3. Elevation & Multi-Layered Shadows

- `--shadow-xs`: `0 1px 2px 0 rgba(15, 23, 42, 0.05)`
- `--shadow-sm`: `0 1px 3px 0 rgba(15, 23, 42, 0.08), 0 1px 2px -1px rgba(15, 23, 42, 0.06)`
- `--shadow-md`: `0 4px 6px -1px rgba(15, 23, 42, 0.08), 0 2px 4px -2px rgba(15, 23, 42, 0.04)`
- `--shadow-lg`: `0 10px 15px -3px rgba(15, 23, 42, 0.08), 0 4px 6px -4px rgba(15, 23, 42, 0.04)`
- `--shadow-xl`: `0 20px 25px -5px rgba(15, 23, 42, 0.08), 0 8px 10px -6px rgba(15, 23, 42, 0.04)`

### 2.4. Border Radii

- `--radius-sm`: `6px` (Badges, tags, small inputs)
- `--radius-md`: `10px` (Buttons, form fields, dropdowns)
- `--radius-lg`: `16px` (Product cards, hero containers, modals)
- `--radius-full`: `9999px` (Pill badges, avatar icons)

---

## 3. UI Component Architecture

### 3.1. Navigation & Header
- Sticky navbar with subtle backdrop filter (`backdrop-filter: blur(8px)`).
- Clear brand logo with intelligence spark icon and "CartIQ" logotype.
- Active state indicator underline for current section.
- Cart pill badge displaying live item count in contrasting emerald badge.
- Contextual user profile pill with avatar placeholder.

### 3.2. Product Cards
- Aspect ratio 16:10 product graphic container with category icon or vector silhouette.
- Role Badge: `Primary Device` (gold badge) vs `Accessory` (slate badge).
- Stock indicator:
  - `In Stock` (green dot)
  - `Only X Left` (amber pulse)
  - `Out of Stock` (red dot)
- Specification tags (e.g. `15.6" IPS`, `USB-C 65W`, `512GB NVMe`).
- Compatibility summary badge with tooltip or popover.
- Clear price in INR (`₹XX,XXX`) with large primary weight.

### 3.3. Budget Gauge & Utilization Bar
Multi-stage progressive health indicator:
- **Safe Zone ($\le 80\%$)**: Solid Emerald `#059669`.
- **Caution Zone ($81\% - 100\%$)**: Amber `#D97706`.
- **Violation Zone ($> 100\%$)**: Red `#DC2626` with pulsing warning tag and automatic over-budget alert banner.

### 3.4. Optimization Comparison Matrix
Side-by-side Before/After diff card:
- Left Column: **Current Cart** (Total cost, list of items to be replaced).
- Right Column: **Optimized Cart** (New total, proposed cheaper substitutes).
- Center Callout: **Net Savings Badge** (`Saves ₹X,XXX`) with percentage reduction.

### 3.5. Goal-Based Decision Studio
- Goal selector cards featuring hero icons and bulleted essential hardware specifications.
- Interactive strategy cards with mathematical formulas:
  - *Max Savings*: $C(X) \to \min$
  - *Balanced Value*: $0.60 \times \text{Utility} + 0.40 \times \text{Savings}$
  - *Max Suitability*: $U(X) \to \max$
- Live telemetry badge showing runtime in ms and state-space node count.

---

## 4. Accessibility & Inclusive Design Standards

1. **Keyboard Focus Ring**:
   Every `:focus-visible` element receives a prominent `2px solid #6366F1` ring with `2px` offset.
2. **Form Accessibility**:
   Every input has an associated `<label>` or explicit `aria-label`.
3. **Screen Reader Notifications**:
   Dynamic cart mutations and toast alerts are piped through an `<div aria-live="polite">` container.
4. **Motion Preferences**:
   ```css
   @media (prefers-reduced-motion: reduce) {
     *, *::before, *::after {
       animation-duration: 0.01ms !important;
       animation-iteration-count: 1 !important;
       transition-duration: 0.01ms !important;
       scroll-behavior: auto !important;
     }
   }
   ```
