/**
 * CartIQ Canvas V1 — Interactive Visual Setup Workspace
 *
 * Manages an independent client-side setup draft with:
 * - Strict user isolation across booth sessions / account switches
 * - Undo/Redo stack + two-step Reset confirmation
 * - Debounced read-only server evaluation + sequence guard against stale responses
 * - Non-mutating Before/After optimization preview + explicit confirm
 * - Explicit atomic "Apply Setup to Cart" + separate Checkout navigation
 */
(function () {
  'use strict';

  const root = document.getElementById('cartiq-canvas-root');
  if (!root) return;

  function readJsonScript(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return null;
    }
  }

  const BOOTSTRAP = readJsonScript('canvas-bootstrap-data') || { products: [], categories: [], goals: [], presets: [] };
  const USER_SNAPSHOT = readJsonScript('canvas-user-snapshot-data') || { has_items: false, items: [], budget_paise: null, cart_fingerprint: '' };
  const CONFIG = readJsonScript('canvas-config-data') || { user_key: 'anon', is_authenticated: false, initial_goal: 'coding', initial_preset: '' };
  const URLS = readJsonScript('canvas-urls-data') || {};

  const PRODUCT_BY_SKU = Object.create(null);
  (BOOTSTRAP.products || []).forEach((p) => {
    PRODUCT_BY_SKU[p.sku] = p;
  });

  // ── User-Isolated Draft Storage ──────────────────────────────────────────
  const STORAGE_PREFIX = 'cartiq_canvas_draft_v1_';
  const LAST_USER_KEY = 'cartiq_canvas_last_user';
  const USER_DRAFT_KEY = `${STORAGE_PREFIX}${CONFIG.user_key}`;

  function isolateSharedKioskStorage() {
    try {
      const prevUser = window.localStorage.getItem(LAST_USER_KEY);
      if (prevUser && prevUser !== CONFIG.user_key) {
        for (let i = window.localStorage.length - 1; i >= 0; i -= 1) {
          const k = window.localStorage.key(i);
          if (k && k.startsWith(STORAGE_PREFIX) && k !== USER_DRAFT_KEY) {
            window.localStorage.removeItem(k);
          }
        }
      }
      window.localStorage.setItem(LAST_USER_KEY, CONFIG.user_key);
    } catch (e) { /* Ignore private browsing storage constraints */ }
  }
  isolateSharedKioskStorage();

  // ── Application State ────────────────────────────────────────────────────
  const MAX_HISTORY = 30;
  let state = {
    items: [], // [{ sku, qty, locked }]
    goal: CONFIG.initial_goal || 'coding',
    strategy: 'balanced_value',
    algorithm: 'backtracking',
    budget_paise: BOOTSTRAP.default_budget_paise || 6500000,
    preserve_primary: false,
  };

  let undoStack = [];
  let redoStack = [];
  let selectedSku = null;
  let activeCatFilter = 'all';
  let activeRoleFilter = 'all';
  let searchQuery = '';
  let evalSeq = 0;
  let optSeq = 0;
  let evalTimer = null;
  let latestEval = null;
  let latestPreview = null;
  let serverCartHasItems = Boolean(USER_SNAPSHOT.has_items);
  let loadedCartFingerprint = CONFIG.is_authenticated ? (USER_SNAPSHOT.cart_fingerprint || '') : '';

  // ── DOM References ───────────────────────────────────────────────────────
  const goalSelect = document.getElementById('canvas-goal-select');
  const strategySelect = document.getElementById('canvas-strategy-select');
  const algoSelect = document.getElementById('canvas-algo-select');
  const presetSelect = document.getElementById('canvas-preset-select');
  const loadCartBtn = document.getElementById('canvas-load-cart-btn');
  const undoBtn = document.getElementById('canvas-undo-btn');
  const redoBtn = document.getElementById('canvas-redo-btn');
  const resetBtn = document.getElementById('canvas-reset-btn');
  const resetConfirmBtn = document.getElementById('canvas-reset-confirm-btn');
  const resetCancelBtn = document.getElementById('canvas-reset-cancel-btn');
  const syncPill = document.getElementById('canvas-sync-pill');
  const alertRegion = document.getElementById('canvas-alert-region');
  const alertBox = document.getElementById('canvas-alert-box');
  const alertText = document.getElementById('canvas-alert-text');
  const alertClose = document.getElementById('canvas-alert-close');

  const searchInput = document.getElementById('canvas-search-input');
  const discoveryList = document.getElementById('canvas-discovery-list');
  const discoveryCount = document.getElementById('canvas-discovery-count');
  const categoryChipsContainer = document.getElementById('canvas-category-chips');

  const stageEl = document.getElementById('canvas-stage');
  const edgesSvg = document.getElementById('canvas-edges-svg');
  const emptyStateEl = document.getElementById('canvas-empty-state');
  const quickStartersEl = document.getElementById('canvas-quick-starters');
  const graphNodesEl = document.getElementById('canvas-graph-nodes');
  const primarySlotEl = document.getElementById('canvas-primary-slot');
  const accessoriesGridEl = document.getElementById('canvas-accessories-grid');
  const stageWarningsEl = document.getElementById('canvas-stage-warnings');
  const compatBadge = document.getElementById('canvas-compat-badge');
  const nodeCountLabel = document.getElementById('canvas-node-count-label');
  const nodeInspectorEl = document.getElementById('canvas-node-inspector');
  const preservePrimaryToggle = document.getElementById('canvas-preserve-primary-toggle');

  const fpShortEl = document.getElementById('canvas-fp-short');
  const budgetStateBadge = document.getElementById('canvas-budget-state-badge');
  const totalCostDisplay = document.getElementById('canvas-total-cost-display');
  const remainingLabel = document.getElementById('canvas-remaining-label');
  const remainingValue = document.getElementById('canvas-remaining-value');
  const budgetProgressBar = document.getElementById('canvas-budget-progress-bar');
  const noBudgetToggle = document.getElementById('canvas-no-budget-toggle');
  const budgetInput = document.getElementById('canvas-budget-input');
  const budgetSlider = document.getElementById('canvas-budget-slider');
  const goalSlotsEl = document.getElementById('canvas-goal-slots');
  const essentialsBadge = document.getElementById('canvas-essentials-badge');
  const missingEssentialsMsg = document.getElementById('canvas-missing-essentials-msg');
  const lockedSummaryEl = document.getElementById('canvas-locked-summary');
  const optimizeBtn = document.getElementById('canvas-optimize-btn');
  const optPreviewPanel = document.getElementById('canvas-opt-preview-panel');
  const suggestionsListEl = document.getElementById('canvas-suggestions-list');

  const applyCartBtn = document.getElementById('canvas-apply-cart-btn');
  const applyConfirmBox = document.getElementById('canvas-apply-confirm-box');
  const confirmReplaceBtn = document.getElementById('canvas-confirm-replace-btn');
  const confirmMergeBtn = document.getElementById('canvas-confirm-merge-btn');
  const confirmCancelBtn = document.getElementById('canvas-confirm-cancel-btn');
  const checkoutLink = document.getElementById('canvas-checkout-link');

  // ── Utilities ────────────────────────────────────────────────────────────
  function cloneStateSnapshot(src) {
    return {
      items: (src.items || []).map((i) => ({ sku: i.sku, qty: i.qty, locked: Boolean(i.locked) })),
      goal: src.goal,
      strategy: src.strategy,
      algorithm: src.algorithm,
      budget_paise: src.budget_paise,
      preserve_primary: Boolean(src.preserve_primary),
    };
  }

  function escapeStr(str) {
    if (typeof window.escapeHtml === 'function') {
      return window.escapeHtml(str);
    }
    const div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
  }

  function getToken() {
    if (typeof window.getCsrfToken === 'function') {
      return window.getCsrfToken();
    }
    const el = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return el ? el.value : '';
  }

  async function apiPostJson(url, payload) {
    const resp = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getToken(),
      },
      body: JSON.stringify(payload),
    });
    return resp.json();
  }

  function showBanner(msg, type) {
    if (!alertRegion || !alertBox || !alertText) return;
    alertBox.className = `alert py-2 px-3 mb-0 d-flex align-items-center justify-content-between gap-2 ${
      type === 'error' ? 'alert-danger' : type === 'success' ? 'alert-success' : 'alert-warning'
    }`;
    alertText.textContent = msg;
    alertRegion.classList.remove('d-none');
  }

  function hideBanner() {
    if (alertRegion) alertRegion.classList.add('d-none');
  }
  if (alertClose) alertClose.addEventListener('click', hideBanner);

  function saveDraftToLocalStorage() {
    try {
      window.localStorage.setItem(USER_DRAFT_KEY, JSON.stringify(state));
    } catch (e) { /* Ignore storage quota errors */ }
  }

  function restoreDraftFromLocalStorage() {
    try {
      const raw = window.localStorage.getItem(USER_DRAFT_KEY);
      if (!raw) return false;
      const parsed = JSON.parse(raw);
      if (!parsed || !Array.isArray(parsed.items)) return false;
      const validItems = parsed.items.filter((it) => it && PRODUCT_BY_SKU[it.sku]);
      state.items = validItems.map((it) => ({
        sku: it.sku,
        qty: Number.isInteger(it.qty) && it.qty >= 1 && it.qty <= 100 ? it.qty : 1,
        locked: Boolean(it.locked),
      }));
      if (parsed.goal) state.goal = parsed.goal;
      if (parsed.strategy) state.strategy = parsed.strategy;
      if (parsed.algorithm) state.algorithm = parsed.algorithm;
      if (parsed.budget_paise === null || (Number.isInteger(parsed.budget_paise) && parsed.budget_paise >= 10000)) {
        state.budget_paise = parsed.budget_paise;
      }
      state.preserve_primary = Boolean(parsed.preserve_primary);
      return true;
    } catch (e) {
      return false;
    }
  }

  // ── State Mutation Helpers (Undo/Redo + Stale Preview Clear) ─────────────
  function pushHistorySnapshot() {
    undoStack.push(cloneStateSnapshot(state));
    if (undoStack.length > MAX_HISTORY) undoStack.shift();
    redoStack = [];
    updateHistoryButtons();
  }

  function updateHistoryButtons() {
    if (undoBtn) undoBtn.disabled = undoStack.length === 0;
    if (redoBtn) redoBtn.disabled = redoStack.length === 0;
  }

  function clearOptimizationPreview() {
    latestPreview = null;
    if (optPreviewPanel) {
      optPreviewPanel.classList.add('d-none');
      optPreviewPanel.innerHTML = '';
    }
  }

  function commitMutation(mutatorFn, recordHistory = true) {
    if (recordHistory) pushHistorySnapshot();
    clearOptimizationPreview();
    hideBanner();
    mutatorFn();
    syncControlsFromState();
    saveDraftToLocalStorage();
    renderDiscoveryList();
    scheduleEvaluate();
  }

  function syncControlsFromState() {
    if (goalSelect) goalSelect.value = state.goal;
    if (strategySelect) strategySelect.value = state.strategy;
    if (algoSelect) algoSelect.value = state.algorithm;
    if (preservePrimaryToggle) preservePrimaryToggle.checked = Boolean(state.preserve_primary);

    const hasBudget = state.budget_paise !== null && state.budget_paise !== undefined;
    if (noBudgetToggle) noBudgetToggle.checked = !hasBudget;
    if (budgetInput) {
      budgetInput.disabled = !hasBudget;
      if (hasBudget) budgetInput.value = String(Math.round(state.budget_paise / 100));
    }
    if (budgetSlider) {
      budgetSlider.disabled = !hasBudget;
      if (hasBudget) {
        const clamped = Math.min(250000, Math.max(15000, Math.round(state.budget_paise / 100)));
        budgetSlider.value = String(clamped);
      }
    }
    updateHistoryButtons();
  }

  // ── Draft Item Actions ───────────────────────────────────────────────────
  function addProductToDraft(sku, { asPrimarySwap = false } = {}) {
    const prod = PRODUCT_BY_SKU[sku];
    if (!prod) return;
    if (!prod.in_stock) {
      showBanner(`${prod.name} is currently out of stock and cannot be added.`, 'warning');
      return;
    }

    commitMutation(() => {
      const existing = state.items.find((i) => i.sku === sku);
      if (existing) {
        if (prod.role !== 'primary' && existing.qty < prod.stock) {
          existing.qty += 1;
        }
        selectedSku = sku;
        return;
      }
      if (prod.role === 'primary') {
        // Keep one primary unless already present; swap existing primary cleanly
        if (asPrimarySwap || state.items.some((i) => PRODUCT_BY_SKU[i.sku] && PRODUCT_BY_SKU[i.sku].role === 'primary')) {
          state.items = state.items.filter((i) => !(PRODUCT_BY_SKU[i.sku] && PRODUCT_BY_SKU[i.sku].role === 'primary'));
        }
        state.items.unshift({ sku, qty: 1, locked: Boolean(state.preserve_primary) });
      } else {
        if (state.items.length >= 20) {
          showBanner('Canvas draft allows at most 20 items.', 'warning');
          return;
        }
        state.items.push({ sku, qty: 1, locked: false });
      }
      selectedSku = sku;
    });
  }

  function removeProductFromDraft(sku) {
    commitMutation(() => {
      state.items = state.items.filter((i) => i.sku !== sku);
      if (selectedSku === sku) {
        selectedSku = state.items.length > 0 ? state.items[0].sku : null;
      }
    });
  }

  function toggleProductLock(sku) {
    commitMutation(() => {
      const item = state.items.find((i) => i.sku === sku);
      if (item) item.locked = !item.locked;
    });
  }

  function adjustItemQty(sku, delta) {
    const prod = PRODUCT_BY_SKU[sku];
    if (!prod) return;
    if (prod.role === 'primary') return;
    const item = state.items.find((i) => i.sku === sku);
    if (!item) return;
    const nextQty = item.qty + delta;
    if (nextQty < 1) {
      removeProductFromDraft(sku);
      return;
    }
    if (nextQty > Math.min(100, prod.stock || 100)) {
      showBanner(`Only ${prod.stock} units of ${prod.name} are available.`, 'warning');
      return;
    }
    commitMutation(() => {
      item.qty = nextQty;
    });
  }

  function swapDraftSku(oldSku, newSku) {
    if (!PRODUCT_BY_SKU[newSku]) return;
    commitMutation(() => {
      const idx = state.items.findIndex((i) => i.sku === oldSku);
      const oldQty = idx >= 0 ? state.items[idx].qty : 1;
      state.items = state.items.filter((i) => i.sku !== oldSku && i.sku !== newSku);
      state.items.push({ sku: newSku, qty: Math.min(oldQty, PRODUCT_BY_SKU[newSku].stock || 1), locked: false });
      selectedSku = newSku;
    });
  }

  function applyPreset(presetId) {
    const preset = (BOOTSTRAP.presets || []).find((p) => p.id === presetId);
    if (!preset) return;
    commitMutation(() => {
      state.items = preset.items.map((i) => ({ sku: i.sku, qty: i.qty || 1, locked: Boolean(i.locked) }));
      state.goal = preset.goal || 'coding';
      state.strategy = preset.strategy || 'balanced_value';
      state.algorithm = preset.algorithm || 'backtracking';
      state.budget_paise = preset.budget_paise;
      selectedSku = state.items.length > 0 ? state.items[0].sku : null;
    });
  }

  function loadAuthenticatedCart() {
    if (!CONFIG.is_authenticated || !USER_SNAPSHOT) return;
    if (!USER_SNAPSHOT.items || USER_SNAPSHOT.items.length === 0) {
      showBanner('Your active server cart is currently empty.', 'info');
      return;
    }
    commitMutation(() => {
      state.items = USER_SNAPSHOT.items.map((i) => ({ sku: i.sku, qty: i.qty || 1, locked: Boolean(i.locked) }));
      state.budget_paise = USER_SNAPSHOT.budget_paise !== null ? USER_SNAPSHOT.budget_paise : state.budget_paise;
      selectedSku = state.items.length > 0 ? state.items[0].sku : null;
    });
    showBanner('Loaded your active shopping cart into Canvas draft.', 'success');
  }

  // ── Left Discovery Panel Render ──────────────────────────────────────────
  function renderQuickStarters() {
    if (!quickStartersEl) return;
    const primaries = (BOOTSTRAP.products || []).filter((p) => p.role === 'primary' && p.in_stock).slice(0, 3);
    quickStartersEl.innerHTML = primaries.map((p) => `
      <button type="button" class="canvas-btn-ghost quick-start-btn" data-sku="${escapeStr(p.sku)}">
        + ${escapeStr(p.name)} (${escapeStr('\u20B9' + p.formatted_price)})
      </button>
    `).join('');
  }

  function renderDiscoveryList() {
    if (!discoveryList) return;
    const q = searchQuery.trim().toLowerCase();
    const compatMap = (latestEval && latestEval.discovery_compatibility) || {};
    const draftSkuSet = new Set(state.items.map((i) => i.sku));

    const filtered = (BOOTSTRAP.products || []).filter((p) => {
      if (activeCatFilter !== 'all' && p.category_slug !== activeCatFilter) return false;
      if (activeRoleFilter !== 'all' && p.role !== activeRoleFilter) return false;
      if (q) {
        const hay = `${p.sku} ${p.name} ${p.brand} ${p.category} ${p.specs_summary.join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (discoveryCount) {
      discoveryCount.textContent = `${filtered.length} SKUs`;
    }

    if (filtered.length === 0) {
      discoveryList.innerHTML = `
        <div class="text-center py-4 px-2 text-secondary small">
          No hardware matches your current filter. Clear search or switch categories.
        </div>
      `;
      return;
    }

    discoveryList.innerHTML = filtered.map((p) => {
      const inDraft = draftSkuSet.has(p.sku);
      const compat = compatMap[p.sku] || { status: 'no_primary', reason: 'Add a laptop to inspect compatibility.' };
      let badgeClass = 'canvas-pill-neutral';
      let badgeText = 'Pick Primary';
      if (p.role === 'primary') {
        badgeClass = inDraft ? 'canvas-pill-compat' : 'canvas-pill-neutral';
        badgeText = inDraft ? 'Active Primary' : 'Primary Anchor';
      } else if (compat.status === 'compatible') {
        badgeClass = 'canvas-pill-compat';
        badgeText = 'Compatible';
      } else if (compat.status === 'incompatible') {
        badgeClass = 'canvas-pill-incompat';
        badgeText = 'Incompatible';
      } else if (compat.status === 'unknown') {
        badgeClass = 'canvas-pill-unknown';
        badgeText = 'Unverified';
      }

      const btnLabel = !p.in_stock
        ? 'Out of Stock'
        : p.role === 'primary'
          ? (inDraft ? 'Selected' : 'Set Primary')
          : (inDraft ? 'In Setup' : '+ Add');

      const specsLine = (p.specs_summary || []).slice(0, 2).join(' · ');

      return `
        <article class="canvas-catalog-item ${inDraft ? 'is-selected-in-draft' : ''}">
          <div class="d-flex gap-2 align-items-start">
            <img src="${escapeStr(p.image_url)}" alt="${escapeStr(p.name)}" class="canvas-thumb-sm" loading="lazy">
            <div class="flex-grow-1 min-w-0">
              <div class="d-flex justify-content-between align-items-center gap-1 mb-1">
                <span class="canvas-mono-label">${escapeStr(p.brand)} · ${escapeStr(p.sku)}</span>
                <span class="canvas-status-pill ${badgeClass}" title="${escapeStr(compat.reason || '')}">${escapeStr(badgeText)}</span>
              </div>
              <div class="small fw-semibold text-white text-truncate" title="${escapeStr(p.name)}">${escapeStr(p.name)}</div>
              ${specsLine ? `<div class="text-secondary text-truncate" style="font-size: 0.72rem;">${escapeStr(specsLine)}</div>` : ''}
              <div class="d-flex justify-content-between align-items-center mt-2">
                <div>
                  <span class="canvas-mono-num small fw-bold text-white">\u20B9${escapeStr(p.formatted_price)}</span>
                  <span class="ms-1 text-secondary" style="font-size: 0.7rem;">${p.in_stock ? `Stock: ${p.stock}` : 'Out of stock'}</span>
                </div>
                <button type="button"
                        class="canvas-btn-ghost py-1 px-2 discovery-add-btn"
                        data-sku="${escapeStr(p.sku)}"
                        ${!p.in_stock ? 'disabled' : ''}>
                  ${escapeStr(btnLabel)}
                </button>
              </div>
            </div>
          </div>
        </article>
      `;
    }).join('');
  }

  // ── Debounced Server Evaluation ──────────────────────────────────────────
  function scheduleEvaluate() {
    if (evalTimer) clearTimeout(evalTimer);
    if (syncPill) {
      syncPill.textContent = 'Evaluating...';
      syncPill.className = 'canvas-status-pill canvas-pill-neutral';
    }
    evalTimer = setTimeout(runEvaluate, 110);
  }

  async function runEvaluate() {
    const mySeq = ++evalSeq;
    try {
      const resp = await apiPostJson(URLS.evaluate, {
        items: state.items,
        goal: state.goal,
        strategy: state.strategy,
        algorithm: state.algorithm,
        budget_paise: state.budget_paise,
        preserve_primary: state.preserve_primary,
      });

      if (mySeq !== evalSeq) return; // Discard stale evaluation response

      if (!resp || resp.status !== 'ok') {
        if (syncPill) {
          syncPill.textContent = 'Sync Error';
          syncPill.className = 'canvas-status-pill canvas-pill-incompat';
        }
        showBanner((resp && resp.message) || 'Unable to evaluate setup against server catalogue.', 'error');
        return;
      }

      latestEval = resp;
      if (syncPill) {
        syncPill.textContent = 'Live Sync';
        syncPill.className = 'canvas-status-pill canvas-pill-compat';
      }
      renderWorkspaceAndInspector(resp);
    } catch (err) {
      if (mySeq !== evalSeq) return;
      if (syncPill) {
        syncPill.textContent = 'Offline / Error';
        syncPill.className = 'canvas-status-pill canvas-pill-incompat';
      }
      showBanner('Network error communicating with Canvas evaluation endpoint.', 'error');
    }
  }

  // ── Render Central Workspace + Inspector from Live Evaluation ────────────
  function renderWorkspaceAndInspector(evalData) {
    renderStageNodes(evalData);
    renderNodeInspector(evalData);
    renderDiscoveryList();
    renderInspectorTelemetry(evalData);
    window.requestAnimationFrame(() => drawStageEdges(evalData));
  }

  function renderStageNodes(evalData) {
    const nodes = evalData.nodes || [];
    const missingEssentials = (evalData.goal_coverage && evalData.goal_coverage.missing_essentials) || [];

    if (nodeCountLabel) {
      nodeCountLabel.textContent = `${nodes.length} Node${nodes.length === 1 ? '' : 's'}`;
    }

    // Warnings (multi-primary or min_specs)
    const warnings = [];
    if (evalData.multiple_primaries) {
      warnings.push('Multiple primary devices selected. Keep a single primary anchor to run full compatibility verification.');
    }
    const minSpecStatus = evalData.goal && evalData.goal.min_specs_status;
    if (evalData.primary_sku && minSpecStatus && !minSpecStatus.satisfied) {
      warnings.push(minSpecStatus.message);
    }
    if (warnings.length > 0 && stageWarningsEl) {
      stageWarningsEl.classList.remove('d-none');
      stageWarningsEl.innerHTML = warnings.map((w) => `
        <div class="alert alert-warning py-2 px-3 mb-2 small d-flex align-items-center gap-2">
          <i class="bi bi-exclamation-triangle-fill" aria-hidden="true"></i>
          <span>${escapeStr(w)}</span>
        </div>
      `).join('');
    } else if (stageWarningsEl) {
      stageWarningsEl.classList.add('d-none');
      stageWarningsEl.innerHTML = '';
    }

    // Compatibility header pill
    const cs = evalData.compatibility_summary || {};
    if (compatBadge) {
      if (!evalData.primary_sku && !evalData.multiple_primaries) {
        compatBadge.className = 'canvas-status-pill canvas-pill-neutral';
        compatBadge.textContent = 'No Primary Anchor';
      } else if (evalData.multiple_primaries) {
        compatBadge.className = 'canvas-status-pill canvas-pill-unknown';
        compatBadge.textContent = 'Multiple Primaries';
      } else if (cs.incompatible > 0) {
        compatBadge.className = 'canvas-status-pill canvas-pill-incompat';
        compatBadge.textContent = `${cs.incompatible} Incompatible`;
      } else if (cs.unknown > 0) {
        compatBadge.className = 'canvas-status-pill canvas-pill-unknown';
        compatBadge.textContent = `${cs.unknown} Unverified (Default-Deny)`;
      } else if (cs.total_accessories === 0) {
        compatBadge.className = 'canvas-status-pill canvas-pill-compat';
        compatBadge.textContent = 'Primary Ready';
      } else {
        compatBadge.className = 'canvas-status-pill canvas-pill-compat';
        compatBadge.textContent = `${cs.verified_compatible}/${cs.total_accessories} Verified`;
      }
    }

    if (nodes.length === 0) {
      emptyStateEl.classList.remove('d-none');
      graphNodesEl.classList.add('d-none');
      edgesSvg.innerHTML = '';
      return;
    }

    emptyStateEl.classList.add('d-none');
    graphNodesEl.classList.remove('d-none');

    if (!selectedSku || !nodes.some((n) => n.sku === selectedSku)) {
      selectedSku = nodes[0].sku;
    }

    const primaries = nodes.filter((n) => n.role === 'primary');
    const accessories = nodes.filter((n) => n.role !== 'primary');

    primarySlotEl.innerHTML = primaries.map((n) => renderNodeCardHtml(n, true)).join('');

    const accCardsHtml = accessories.map((n) => renderNodeCardHtml(n, false)).join('');
    const ghostCardsHtml = missingEssentials.map((m) => `
      <button type="button" class="canvas-ghost-slot text-start" data-filter-cat="${escapeStr(m.slug)}">
        <div class="d-flex justify-content-between align-items-center w-100">
          <span class="canvas-mono-label" style="color: #FCD34D;">Missing Essential</span>
          <i class="bi bi-plus-circle" aria-hidden="true"></i>
        </div>
        <div class="fw-semibold text-white small">${escapeStr(m.name)}</div>
        <div class="small text-secondary" style="font-size: 0.74rem;">Click to browse verified ${escapeStr(m.name.toLowerCase())}</div>
      </button>
    `).join('');

    accessoriesGridEl.innerHTML = accCardsHtml + ghostCardsHtml;
  }

  function renderNodeCardHtml(n, isPrimarySlot) {
    const isSelected = n.sku === selectedSku;
    let roleCls = '';
    let pillCls = 'canvas-pill-neutral';
    let pillText = 'Pending';

    if (n.role === 'primary') {
      roleCls = n.compat_status === 'conflict' ? 'node-unknown' : 'node-primary';
      pillCls = n.compat_status === 'conflict' ? 'canvas-pill-incompat' : 'canvas-pill-compat';
      pillText = n.compat_status === 'conflict' ? 'Conflict' : 'Primary Anchor';
    } else if (n.compat_status === 'compatible') {
      roleCls = 'node-compat';
      pillCls = 'canvas-pill-compat';
      pillText = 'Compatible';
    } else if (n.compat_status === 'incompatible') {
      roleCls = 'node-incompat';
      pillCls = 'canvas-pill-incompat';
      pillText = 'Incompatible';
    } else {
      roleCls = 'node-unknown';
      pillCls = 'canvas-pill-unknown';
      pillText = 'Unknown (Blocked)';
    }

    const lockCls = n.locked ? 'node-locked' : '';
    const activeCls = isSelected ? 'is-active-node' : '';

    return `
      <div class="canvas-node-card ${roleCls} ${lockCls} ${activeCls}"
           data-node-sku="${escapeStr(n.sku)}"
           role="button"
           tabindex="0"
           aria-pressed="${isSelected ? 'true' : 'false'}"
           aria-label="Inspect ${escapeStr(n.name)}">
        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
          <div class="d-flex align-items-center gap-2 min-w-0">
            <img src="${escapeStr(n.image_url)}" alt="" class="canvas-thumb-sm">
            <div class="min-w-0">
              <div class="canvas-mono-label text-truncate">${escapeStr(n.category)} · ${escapeStr(n.sku)}</div>
              <div class="small fw-semibold text-white text-truncate">${escapeStr(n.name)}</div>
            </div>
          </div>
          <button type="button" class="canvas-btn-ghost py-0 px-2 node-lock-btn"
                  data-sku="${escapeStr(n.sku)}"
                  aria-pressed="${n.locked ? 'true' : 'false'}"
                  aria-label="${n.locked ? 'Unlock' : 'Lock'} ${escapeStr(n.name)}"
                  title="${n.locked ? 'Locked (Protected during optimization)' : 'Unlocked (Can be replaced/upgraded)'}">
            <i class="bi ${n.locked ? 'bi-lock-fill text-success' : 'bi-unlock text-secondary'}" aria-hidden="true"></i>
          </button>
        </div>

        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
          <span class="canvas-status-pill ${pillCls}">${escapeStr(pillText)}</span>
          <span class="canvas-mono-num small fw-bold text-white">\u20B9${escapeStr(n.formatted_line_total)}</span>
        </div>

        ${(!n.stock_sufficient) ? `<div class="small text-danger mb-1">Insufficient stock (avail: ${n.stock})</div>` : ''}
        ${(n.role !== 'primary' && !n.compatible) ? `<div class="small text-light opacity-75 mb-2" style="font-size:0.74rem; line-height:1.35;">${escapeStr(n.compat_reason)}</div>` : ''}

        <div class="d-flex align-items-center justify-content-between gap-2 pt-1 border-top" style="border-color: rgba(255,255,255,0.08) !important;">
          <div class="d-inline-flex align-items-center gap-1">
            ${n.role === 'primary' ? '<span class="small text-secondary" style="font-size:0.72rem;">Qty: 1</span>' : `
              <button type="button" class="canvas-btn-ghost py-0 px-2 node-qty-dec" data-sku="${escapeStr(n.sku)}" aria-label="Decrease quantity of ${escapeStr(n.name)}">-</button>
              <span class="canvas-mono-num small px-1">${n.qty}</span>
              <button type="button" class="canvas-btn-ghost py-0 px-2 node-qty-inc" data-sku="${escapeStr(n.sku)}" aria-label="Increase quantity of ${escapeStr(n.name)}">+</button>
            `}
          </div>
          <button type="button" class="canvas-btn-ghost py-0 px-2 text-danger node-remove-btn"
                  data-sku="${escapeStr(n.sku)}"
                  aria-label="Remove ${escapeStr(n.name)} from setup">
            Remove
          </button>
        </div>
      </div>
    `;
  }

  function drawStageEdges(evalData) {
    if (!edgesSvg || !stageEl) return;
    const nodes = evalData.nodes || [];
    const primaryCard = primarySlotEl.querySelector('.canvas-node-card');
    const accCards = Array.from(accessoriesGridEl.querySelectorAll('.canvas-node-card'));

    if (!primaryCard || accCards.length === 0) {
      edgesSvg.innerHTML = '';
      return;
    }

    const stageRect = stageEl.getBoundingClientRect();
    const pRect = primaryCard.getBoundingClientRect();
    const startX = pRect.left - stageRect.left + (pRect.width / 2);
    const startY = pRect.bottom - stageRect.top;

    const nodeBySku = Object.create(null);
    nodes.forEach((n) => { nodeBySku[n.sku] = n; });

    const paths = accCards.map((card) => {
      const sku = card.getAttribute('data-node-sku');
      const nodeData = nodeBySku[sku];
      const cRect = card.getBoundingClientRect();
      const endX = cRect.left - stageRect.left + (cRect.width / 2);
      const endY = cRect.top - stageRect.top;
      const midY = startY + ((endY - startY) * 0.55);

      let stroke = '#6B7280';
      let dash = '4 4';
      if (nodeData) {
        if (nodeData.compat_status === 'compatible') {
          stroke = '#10B981';
          dash = '0';
        } else if (nodeData.compat_status === 'incompatible') {
          stroke = '#EF4444';
          dash = '6 4';
        } else if (nodeData.compat_status === 'unknown') {
          stroke = '#F59E0B';
          dash = '3 4';
        }
      }

      return `<path d="M ${startX.toFixed(1)} ${startY.toFixed(1)} C ${startX.toFixed(1)} ${midY.toFixed(1)}, ${endX.toFixed(1)} ${midY.toFixed(1)}, ${endX.toFixed(1)} ${endY.toFixed(1)}"
                    fill="none" stroke="${stroke}" stroke-width="1.75" stroke-opacity="0.72"
                    ${dash !== '0' ? `stroke-dasharray="${dash}"` : ''}/>`;
    });

    edgesSvg.innerHTML = paths.join('');
  }

  function renderNodeInspector(evalData) {
    if (!nodeInspectorEl) return;
    const node = (evalData.nodes || []).find((n) => n.sku === selectedSku);
    if (!node) {
      nodeInspectorEl.innerHTML = `
        <div class="small text-secondary">
          Select any hardware node on the Canvas to inspect specifications, compatibility reasons, and quick swap alternatives.
        </div>
      `;
      return;
    }

    const swaps = node.swap_alternatives || [];
    const swapsHtml = swaps.length > 0 ? `
      <div class="mt-2 pt-2 border-top d-flex flex-wrap align-items-center gap-2" style="border-color: rgba(255,255,255,0.08) !important;">
        <span class="canvas-mono-label">Quick Compatible Swaps:</span>
        ${swaps.map((alt) => `
          <button type="button" class="canvas-btn-ghost py-1 px-2 inspector-swap-btn"
                  data-old-sku="${escapeStr(node.sku)}"
                  data-new-sku="${escapeStr(alt.sku)}">
            Use ${escapeStr(alt.name)} (${alt.saves_money ? `-\u20B9${escapeStr(alt.formatted_delta)}` : `+\u20B9${escapeStr(alt.formatted_delta)}`})
          </button>
        `).join('')}
      </div>
    ` : '';

    nodeInspectorEl.innerHTML = `
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2">
        <div>
          <span class="canvas-mono-label">Inspecting · ${escapeStr(node.sku)} · ${escapeStr(node.brand)}</span>
          <div class="fw-semibold text-white">${escapeStr(node.name)}</div>
          <div class="small text-secondary mt-1">${escapeStr(node.compat_reason)}</div>
        </div>
        <div class="text-end">
          <div class="canvas-mono-num fw-bold text-white">\u20B9${escapeStr(node.formatted_price)} / unit</div>
          <div class="small text-secondary">${escapeStr((node.specs_summary || []).join(' · '))}</div>
        </div>
      </div>
      ${swapsHtml}
    `;
  }

  function renderInspectorTelemetry(evalData) {
    if (fpShortEl) {
      fpShortEl.textContent = `#${(evalData.draft_fingerprint || '------').slice(0, 6)}`;
    }
    if (totalCostDisplay) {
      totalCostDisplay.textContent = `\u20B9${evalData.formatted_total}`;
    }

    const bs = evalData.budget_status || {};
    if (budgetStateBadge) {
      const code = bs.status || 'no_budget';
      const badgeMap = {
        no_budget: ['canvas-pill-neutral', bs.label || 'No Budget Set'],
        within_budget: ['canvas-pill-compat', bs.label || 'Within Budget'],
        near_limit: ['canvas-pill-unknown', bs.label || 'Near Budget Limit'],
        budget_reached: ['canvas-pill-compat', bs.label || 'Budget Reached'],
        over_budget: ['canvas-pill-incompat', bs.label || 'Over Budget'],
      };
      const [cls, text] = badgeMap[code] || badgeMap.no_budget;
      budgetStateBadge.className = `canvas-status-pill ${cls}`;
      budgetStateBadge.textContent = text;
    }

    if (remainingLabel && remainingValue) {
      if (bs.status === 'no_budget') {
        remainingLabel.textContent = 'Remaining Budget';
        remainingValue.textContent = 'Unlimited (No Cap)';
        remainingValue.className = 'canvas-mono-num text-secondary';
      } else if (bs.status === 'over_budget') {
        remainingLabel.textContent = 'Over Budget By';
        remainingValue.textContent = `\u20B9${bs.formatted_over_budget_by}`;
        remainingValue.className = 'canvas-mono-num text-danger';
      } else {
        remainingLabel.textContent = 'Remaining Budget';
        remainingValue.textContent = `\u20B9${bs.formatted_remaining}`;
        remainingValue.className = 'canvas-mono-num text-success';
      }
    }

    if (budgetProgressBar) {
      const pct = bs.utilization_pct != null ? Math.min(100, Math.max(0, Number(bs.utilization_pct))) : 0;
      budgetProgressBar.style.width = `${pct}%`;
      budgetProgressBar.setAttribute('aria-valuenow', String(Math.round(pct)));
      budgetProgressBar.className = 'progress-bar ' + (
        bs.status === 'over_budget' ? 'bg-danger' :
        bs.status === 'near_limit' ? 'bg-warning' :
        'bg-success'
      );
    }

    // Goal essentials coverage
    const gc = evalData.goal_coverage || {};
    if (essentialsBadge) {
      if (gc.essentials_satisfied) {
        essentialsBadge.className = 'canvas-status-pill canvas-pill-compat';
        essentialsBadge.textContent = 'Essentials Met';
      } else {
        essentialsBadge.className = 'canvas-status-pill canvas-pill-unknown';
        essentialsBadge.textContent = `${(gc.missing_essentials || []).length} Essential Missing`;
      }
    }
    if (goalSlotsEl) {
      const essHtml = (gc.essential_categories || []).map((s) => `
        <span class="canvas-status-pill ${s.covered ? 'canvas-pill-compat' : 'canvas-pill-incompat'}" title="Essential for goal">
          ${s.covered ? '\u2713' : '!'} Req: ${escapeStr(s.name)}
        </span>
      `).join('');
      const prefHtml = (gc.preferred_categories || []).map((s) => `
        <span class="canvas-status-pill ${s.covered ? 'canvas-pill-compat' : 'canvas-pill-neutral'}" title="Preferred for goal">
          ${s.covered ? '\u2713' : '+'} Pref: ${escapeStr(s.name)}
        </span>
      `).join('');
      goalSlotsEl.innerHTML = essHtml + prefHtml;
    }
    if (missingEssentialsMsg) {
      const miss = gc.missing_essentials || [];
      if (miss.length > 0) {
        missingEssentialsMsg.classList.remove('d-none');
        missingEssentialsMsg.textContent = `Missing essential categories: ${miss.map((m) => m.name).join(', ')}.`;
      } else {
        missingEssentialsMsg.classList.add('d-none');
      }
    }

    if (lockedSummaryEl) {
      const lc = (evalData.locked_skus || []).length;
      lockedSummaryEl.textContent = `${lc} locked`;
    }

    renderSuggestionsList(evalData);
  }

  function renderSuggestionsList(evalData) {
    if (!suggestionsListEl) return;
    const sugs = evalData.suggestions || [];
    if (sugs.length === 0) {
      suggestionsListEl.innerHTML = `<div class="small text-secondary">${escapeStr(evalData.suggestions_message || 'No eligible additions found.')}</div>`;
      return;
    }

    suggestionsListEl.innerHTML = sugs.slice(0, 5).map((rec) => `
      <div class="p-2 rounded-3" style="background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08);">
        <div class="d-flex justify-content-between align-items-start gap-2">
          <div class="min-w-0">
            <div class="canvas-mono-label">${escapeStr(rec.category)} · Score ${escapeStr(rec.score)}</div>
            <div class="small fw-semibold text-white text-truncate">${escapeStr(rec.name)}</div>
            <div class="small text-secondary" style="font-size: 0.72rem; line-height: 1.35;">${escapeStr(rec.reason)}</div>
            <div class="canvas-mono-num text-secondary mt-1" style="font-size: 0.68rem;">
              C:${rec.components.compatibility} · P:${rec.components.priority} · B:${rec.components.budget} · R:${rec.components.rating}
            </div>
          </div>
          <div class="text-end flex-shrink-0">
            <div class="canvas-mono-num small fw-bold text-white mb-1">\u20B9${escapeStr(rec.formatted_price)}</div>
            <button type="button" class="canvas-btn-ghost py-0 px-2 suggestion-add-btn" data-sku="${escapeStr(rec.sku)}">
              + Add
            </button>
          </div>
        </div>
      </div>
    `).join('');
  }

  // ── Non-Mutating Optimization Preview ────────────────────────────────────
  async function runOptimizePreview() {
    if (state.budget_paise === null) {
      showBanner('Please enable and set a target budget before running setup optimization.', 'warning');
      return;
    }

    const myOptSeq = ++optSeq;
    optimizeBtn.disabled = true;
    optimizeBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Searching Setup Space...';

    try {
      const resp = await apiPostJson(URLS.optimize, {
        items: state.items,
        goal: state.goal,
        strategy: state.strategy,
        algorithm: state.algorithm,
        budget_paise: state.budget_paise,
        preserve_primary: state.preserve_primary,
      });

      if (myOptSeq !== optSeq) return;
      renderOptimizationPreview(resp);
    } catch (err) {
      if (myOptSeq !== optSeq) return;
      showBanner('Optimization preview request failed. Your draft remains unchanged.', 'error');
    } finally {
      optimizeBtn.disabled = false;
      optimizeBtn.innerHTML = '<i class="bi bi-sliders2-vertical" aria-hidden="true"></i><span>Optimize Draft Setup</span>';
    }
  }

  function renderOptimizationPreview(preview) {
    if (!optPreviewPanel) return;
    if (!preview || preview.status === 'error' || preview.status === 'no_budget') {
      showBanner((preview && preview.message) || 'Unable to compute optimization preview.', 'warning');
      return;
    }

    optPreviewPanel.classList.remove('d-none');

    if (!preview.feasible) {
      latestPreview = null;
      const badgeCls = preview.is_truncated ? 'canvas-pill-unknown' : 'canvas-pill-incompat';
      const badgeLbl = preview.search_status === 'truncated_infeasible'
        ? 'Truncated Without Solution (Not Proven Infeasible)'
        : preview.search_status === 'greedy_failure'
          ? 'Greedy Failed to Find Feasible Setup'
          : 'Proven Infeasible';

      optPreviewPanel.innerHTML = `
        <div class="d-flex justify-content-between align-items-center mb-2">
          <span class="canvas-status-pill ${badgeCls}">${escapeStr(badgeLbl)}</span>
          <span class="canvas-mono-num small text-secondary">${escapeStr(preview.execution_time_ms || 0)} ms · ${escapeStr(preview.nodes_explored || 0)} nodes</span>
        </div>
        <div class="small text-light mb-2">${escapeStr(preview.reason || 'No feasible combination found under current locks and budget.')}</div>
        <button type="button" class="canvas-btn-ghost py-1 px-2 preview-dismiss-btn">Dismiss</button>
      `;
      return;
    }

    latestPreview = preview;
    const statusMap = {
      exact_optimal: ['canvas-pill-compat', 'Exact Optimum Verified'],
      truncated_feasible: ['canvas-pill-unknown', 'Truncated · Feasible (Optimality Not Guaranteed)'],
      greedy_feasible: ['canvas-pill-neutral', 'Greedy Heuristic Solution'],
    };
    const [pillCls, pillText] = statusMap[preview.search_status] || ['canvas-pill-compat', preview.search_status];

    const diff = preview.diff || { retained: [], substituted: [], added: [], removed: [] };
    let deltaHtml = '';
    if (preview.cost_decreased) {
      deltaHtml = `<span class="text-success fw-semibold">Cost Reduction: \u20B9${escapeStr(preview.formatted_cost_reduction)}</span>`;
    } else if (preview.cost_increased) {
      deltaHtml = `<span class="text-warning fw-semibold">+\u20B9${escapeStr(preview.formatted_cost_reduction)} (added required essentials)</span>`;
    } else {
      deltaHtml = '<span class="text-secondary">Same total cost</span>';
    }

    const diffListHtml = [
      ...(diff.substituted || []).map((s) => `<div class="small text-info">\u21C4 Swap (${escapeStr(s.category)}): ${escapeStr(s.from_name)} \u2192 <strong>${escapeStr(s.to_name)}</strong></div>`),
      ...(diff.added || []).map((a) => `<div class="small text-success">+ Add: <strong>${escapeStr(a.name)}</strong> (\u20B9${escapeStr(a.formatted_line_total)})</div>`),
      ...(diff.removed || []).map((r) => `<div class="small text-danger">- Remove: ${escapeStr(r.name)} (${escapeStr(r.reason)})</div>`),
      ...(diff.retained || []).map((k) => `<div class="small text-secondary">\u2713 Keep: ${escapeStr(k.name)} ${k.locked ? '[Locked]' : ''}</div>`),
    ].join('');

    optPreviewPanel.innerHTML = `
      <div class="d-flex justify-content-between align-items-center gap-1 flex-wrap mb-2">
        <span class="canvas-status-pill ${pillCls}">${escapeStr(pillText)}</span>
        <span class="canvas-mono-num small text-secondary">${escapeStr(preview.execution_time_ms)} ms · ${escapeStr(preview.nodes_explored)} nodes</span>
      </div>
      <div class="small text-secondary mb-2">${escapeStr(preview.optimality_note)}</div>
      <div class="d-flex justify-content-between small mb-1">
        <span>Before: <strong class="canvas-mono-num text-white">\u20B9${escapeStr(preview.formatted_before_total)}</strong></span>
        <span>Proposed: <strong class="canvas-mono-num text-white">\u20B9${escapeStr(preview.formatted_after_total)}</strong></span>
      </div>
      <div class="d-flex justify-content-between small mb-2">
        <span>${deltaHtml}</span>
        <span>Remaining Budget: <strong class="canvas-mono-num text-success">\u20B9${escapeStr(preview.formatted_remaining_budget)}</strong></span>
      </div>
      <div class="d-flex flex-column gap-1 mb-3" style="max-height: 150px; overflow-y: auto;">
        ${diffListHtml}
      </div>
      <div class="d-flex gap-2">
        <button type="button" id="canvas-apply-preview-btn" class="canvas-btn-accent flex-grow-1 py-1">Apply to Draft</button>
        <button type="button" class="canvas-btn-ghost py-1 preview-dismiss-btn">Discard</button>
      </div>
    `;
  }

  function applyOptimizationPreviewToDraft() {
    if (!latestPreview || !latestPreview.feasible) return;
    if (latestEval && latestPreview.draft_fingerprint && latestPreview.draft_fingerprint !== latestEval.draft_fingerprint) {
      showBanner('Draft changed while optimization ran. Please re-run optimization preview.', 'warning');
      clearOptimizationPreview();
      return;
    }
    const nextItems = (latestPreview.proposed_draft_items || []).map((p) => ({
      sku: p.sku,
      qty: p.qty || 1,
      locked: Boolean(p.locked),
    }));
    commitMutation(() => {
      state.items = nextItems;
      selectedSku = nextItems.length > 0 ? nextItems[0].sku : null;
    });
    showBanner('Optimization preview applied to your Canvas draft (cart unchanged until Apply Setup to Cart).', 'success');
  }

  // ── Explicit Apply Setup to Cart (Atomic Server Handoff) ─────────────────
  async function executeApplyToCart(replaceCart) {
    if (!CONFIG.is_authenticated) {
      showBanner('Sign in required to save a setup to your shopping cart.', 'warning');
      return;
    }
    if (!latestEval || (latestEval.nodes || []).length === 0) {
      showBanner('Add at least one item to your Canvas draft before applying to cart.', 'warning');
      return;
    }

    applyCartBtn.disabled = true;
    try {
      const bundlePayload = {
        bundle_items: latestEval.nodes.map((n) => ({
          product_id: n.product_id,
          quantity: n.qty,
          locked: Boolean(n.locked),
          expected_unit_price_paise: n.price_paise,
        })),
        budget_paise: state.budget_paise,
        replace_cart: Boolean(replaceCart),
        expected_cart_fingerprint: loadedCartFingerprint || '',
      };

      const resp = await apiPostJson(URLS.bundle_add, bundlePayload);
      if (resp && resp.status === 'ok') {
        if (applyConfirmBox) applyConfirmBox.classList.add('d-none');
        serverCartHasItems = true;
        loadedCartFingerprint = resp.cart_fingerprint || loadedCartFingerprint;
        if (checkoutLink) checkoutLink.classList.remove('d-none');
        if (typeof window.updateCartUI === 'function') {
          window.updateCartUI(resp);
        }
        showBanner('Setup validated and saved to your shopping cart. You may now review your cart or proceed to Checkout.', 'success');
      } else {
        showBanner((resp && resp.message) || 'Could not apply setup to cart.', 'error');
      }
    } catch (err) {
      showBanner('Failed to apply setup to cart due to a network or validation error.', 'error');
    } finally {
      applyCartBtn.disabled = false;
    }
  }

  // ── Event Wiring ─────────────────────────────────────────────────────────
  if (goalSelect) {
    goalSelect.addEventListener('change', () => commitMutation(() => { state.goal = goalSelect.value; }));
  }
  if (strategySelect) {
    strategySelect.addEventListener('change', () => commitMutation(() => { state.strategy = strategySelect.value; }));
  }
  if (algoSelect) {
    algoSelect.addEventListener('change', () => commitMutation(() => { state.algorithm = algoSelect.value; }));
  }
  if (preservePrimaryToggle) {
    preservePrimaryToggle.addEventListener('change', () => commitMutation(() => {
      state.preserve_primary = Boolean(preservePrimaryToggle.checked);
    }));
  }
  if (presetSelect) {
    presetSelect.addEventListener('change', () => {
      if (presetSelect.value) {
        applyPreset(presetSelect.value);
      }
    });
  }
  if (loadCartBtn) {
    loadCartBtn.addEventListener('click', loadAuthenticatedCart);
  }

  if (undoBtn) {
    undoBtn.addEventListener('click', () => {
      if (undoStack.length === 0) return;
      redoStack.push(cloneStateSnapshot(state));
      state = undoStack.pop();
      clearOptimizationPreview();
      syncControlsFromState();
      saveDraftToLocalStorage();
      renderDiscoveryList();
      scheduleEvaluate();
    });
  }
  if (redoBtn) {
    redoBtn.addEventListener('click', () => {
      if (redoStack.length === 0) return;
      undoStack.push(cloneStateSnapshot(state));
      state = redoStack.pop();
      clearOptimizationPreview();
      syncControlsFromState();
      saveDraftToLocalStorage();
      renderDiscoveryList();
      scheduleEvaluate();
    });
  }

  // 2-Step Inline Reset Confirmation
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      resetBtn.classList.add('d-none');
      resetConfirmBtn.classList.remove('d-none');
      resetCancelBtn.classList.remove('d-none');
    });
  }
  if (resetCancelBtn) {
    resetCancelBtn.addEventListener('click', () => {
      resetConfirmBtn.classList.add('d-none');
      resetCancelBtn.classList.add('d-none');
      resetBtn.classList.remove('d-none');
    });
  }
  if (resetConfirmBtn) {
    resetConfirmBtn.addEventListener('click', () => {
      resetConfirmBtn.classList.add('d-none');
      resetCancelBtn.classList.add('d-none');
      resetBtn.classList.remove('d-none');
      commitMutation(() => {
        state.items = [];
        selectedSku = null;
        if (presetSelect) presetSelect.value = '';
      });
    });
  }

  // Budget controls
  if (noBudgetToggle) {
    noBudgetToggle.addEventListener('change', () => {
      commitMutation(() => {
        state.budget_paise = noBudgetToggle.checked ? null : ((parseInt(budgetInput.value, 10) || 65000) * 100);
      });
    });
  }
  if (budgetSlider) {
    budgetSlider.addEventListener('input', () => {
      if (state.budget_paise === null) return;
      const valPaise = (parseInt(budgetSlider.value, 10) || 65000) * 100;
      budgetInput.value = String(Math.round(valPaise / 100));
      state.budget_paise = valPaise;
      clearOptimizationPreview();
      saveDraftToLocalStorage();
      scheduleEvaluate();
    });
    budgetSlider.addEventListener('change', () => {
      pushHistorySnapshot();
    });
  }
  if (budgetInput) {
    budgetInput.addEventListener('input', () => {
      if (state.budget_paise === null) return;
      const inr = parseInt(budgetInput.value, 10);
      if (Number.isNaN(inr) || inr < 100 || inr > 10000000) return;
      state.budget_paise = inr * 100;
      clearOptimizationPreview();
      if (budgetSlider) {
        budgetSlider.value = String(Math.min(250000, Math.max(15000, inr)));
      }
      saveDraftToLocalStorage();
      scheduleEvaluate();
    });
    budgetInput.addEventListener('change', () => {
      if (state.budget_paise === null) return;
      let inr = parseInt(budgetInput.value, 10);
      if (Number.isNaN(inr) || inr < 100) inr = 100;
      if (inr > 10000000) inr = 10000000;
      commitMutation(() => {
        state.budget_paise = inr * 100;
      });
    });
  }

  // Discovery search & filters
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      searchQuery = searchInput.value || '';
      renderDiscoveryList();
    });
  }
  root.addEventListener('click', (ev) => {
    const target = ev.target;

    const catChip = target.closest('[data-cat-filter]');
    if (catChip) {
      activeCatFilter = catChip.getAttribute('data-cat-filter');
      categoryChipsContainer.querySelectorAll('[data-cat-filter]').forEach((b) => b.classList.toggle('active', b === catChip));
      renderDiscoveryList();
      return;
    }

    const roleChip = target.closest('[data-role-filter]');
    if (roleChip) {
      activeRoleFilter = roleChip.getAttribute('data-role-filter');
      root.querySelectorAll('[data-role-filter]').forEach((b) => b.classList.toggle('active', b === roleChip));
      renderDiscoveryList();
      return;
    }

    const addBtn = target.closest('.discovery-add-btn, .suggestion-add-btn, .quick-start-btn');
    if (addBtn) {
      addProductToDraft(addBtn.getAttribute('data-sku'));
      return;
    }

    const lockBtn = target.closest('.node-lock-btn');
    if (lockBtn) {
      ev.stopPropagation();
      toggleProductLock(lockBtn.getAttribute('data-sku'));
      return;
    }

    const incBtn = target.closest('.node-qty-inc');
    if (incBtn) {
      ev.stopPropagation();
      adjustItemQty(incBtn.getAttribute('data-sku'), 1);
      return;
    }

    const decBtn = target.closest('.node-qty-dec');
    if (decBtn) {
      ev.stopPropagation();
      adjustItemQty(decBtn.getAttribute('data-sku'), -1);
      return;
    }

    const removeBtn = target.closest('.node-remove-btn');
    if (removeBtn) {
      ev.stopPropagation();
      removeProductFromDraft(removeBtn.getAttribute('data-sku'));
      return;
    }

    const swapBtn = target.closest('.inspector-swap-btn');
    if (swapBtn) {
      swapDraftSku(swapBtn.getAttribute('data-old-sku'), swapBtn.getAttribute('data-new-sku'));
      return;
    }

    const ghostBtn = target.closest('.canvas-ghost-slot');
    if (ghostBtn) {
      const cat = ghostBtn.getAttribute('data-filter-cat');
      activeCatFilter = cat;
      categoryChipsContainer.querySelectorAll('[data-cat-filter]').forEach((b) => {
        b.classList.toggle('active', b.getAttribute('data-cat-filter') === cat);
      });
      renderDiscoveryList();
      return;
    }

    const applyPreviewBtn = target.closest('#canvas-apply-preview-btn');
    if (applyPreviewBtn) {
      applyOptimizationPreviewToDraft();
      return;
    }

    const dismissPreviewBtn = target.closest('.preview-dismiss-btn');
    if (dismissPreviewBtn) {
      clearOptimizationPreview();
      return;
    }

    const nodeCard = target.closest('.canvas-node-card');
    if (nodeCard) {
      selectedSku = nodeCard.getAttribute('data-node-sku');
      if (latestEval) {
        renderStageNodes(latestEval);
        renderNodeInspector(latestEval);
        window.requestAnimationFrame(() => drawStageEdges(latestEval));
      }
    }
  });

  // Keyboard selection support on node cards
  root.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter' || ev.key === ' ') {
      const nodeCard = ev.target.closest('.canvas-node-card');
      if (nodeCard && ev.target === nodeCard) {
        ev.preventDefault();
        selectedSku = nodeCard.getAttribute('data-node-sku');
        if (latestEval) {
          renderStageNodes(latestEval);
          renderNodeInspector(latestEval);
          window.requestAnimationFrame(() => drawStageEdges(latestEval));
        }
      }
    }
  });

  if (optimizeBtn) {
    optimizeBtn.addEventListener('click', runOptimizePreview);
  }

  if (applyCartBtn) {
    applyCartBtn.addEventListener('click', () => {
      if (serverCartHasItems && applyConfirmBox) {
        applyConfirmBox.classList.remove('d-none');
      } else {
        executeApplyToCart(true);
      }
    });
  }
  if (confirmReplaceBtn) {
    confirmReplaceBtn.addEventListener('click', () => executeApplyToCart(true));
  }
  if (confirmMergeBtn) {
    confirmMergeBtn.addEventListener('click', () => executeApplyToCart(false));
  }
  if (confirmCancelBtn && applyConfirmBox) {
    confirmCancelBtn.addEventListener('click', () => applyConfirmBox.classList.add('d-none'));
  }

  if (window.ResizeObserver && stageEl) {
    const ro = new window.ResizeObserver(() => {
      if (latestEval) drawStageEdges(latestEval);
    });
    ro.observe(stageEl);
  } else {
    window.addEventListener('resize', () => {
      if (latestEval) drawStageEdges(latestEval);
    });
  }

  // ── Boot Sequence ────────────────────────────────────────────────────────
  renderQuickStarters();
  if (CONFIG.initial_preset && (BOOTSTRAP.presets || []).some((p) => p.id === CONFIG.initial_preset)) {
    applyPreset(CONFIG.initial_preset);
  } else {
    const restored = restoreDraftFromLocalStorage();
    if (!restored && CONFIG.is_authenticated && USER_SNAPSHOT.has_items) {
      // Load initial authenticated cart view safely without mutating localStorage of another user
      state.items = (USER_SNAPSHOT.items || []).map((i) => ({ sku: i.sku, qty: i.qty || 1, locked: Boolean(i.locked) }));
      if (USER_SNAPSHOT.budget_paise !== null) state.budget_paise = USER_SNAPSHOT.budget_paise;
    }
    syncControlsFromState();
    saveDraftToLocalStorage();
    renderDiscoveryList();
    runEvaluate();
  }
})();
