/**
 * CartIQ — cart.js
 * Vanilla JS for cart mutations, recommendations, greedy optimization, and bundles.
 * Communicates with Django JSON endpoints using Fetch API.
 */

'use strict';

// Active global state
window.activeOptimizationStrategy = 'min_changes';
window.activeProposal = null;

/* ===================================================================
   CSRF TOKEN
   =================================================================== */
function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : '';
}

/* ===================================================================
   postJSON & getJSON helpers
   =================================================================== */
async function _parseApiResponse(response) {
  const contentType = response.headers.get('content-type') || '';
  if (response.redirected && response.url && response.url.includes('/login/')) {
    const authErr = new Error('Please sign in to continue.');
    authErr.status = 401;
    authErr.requiresLogin = true;
    authErr.redirectUrl = response.url;
    throw authErr;
  }
  if (!contentType.includes('application/json')) {
    const nonJsonErr = new Error(
      response.status >= 400
        ? `Request failed (${response.status}). Please try again.`
        : 'Session expired. Please sign in to continue.'
    );
    nonJsonErr.status = response.status || 401;
    nonJsonErr.requiresLogin = response.status === 200 || response.status === 401 || response.status === 403;
    throw nonJsonErr;
  }

  let json;
  try {
    json = await response.json();
  } catch {
    json = {};
  }

  if (!response.ok) {
    const errorObj = new Error(json.message || `Server error (${response.status})`);
    errorObj.status = response.status;
    errorObj.data = json;
    throw errorObj;
  }

  return json;
}

async function postJSON(url, data) {
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCsrfToken(),
    },
    body: JSON.stringify(data),
  });
  return _parseApiResponse(response);
}

async function getJSON(url) {
  const response = await fetch(url, {
    method: 'GET',
    headers: {
      'Accept': 'application/json',
    },
  });
  return _parseApiResponse(response);
}

/* ===================================================================
   Cart Actions: Add, Update, Remove, Budget, Lock
   =================================================================== */
async function addToCart(productId, quantity = 1) {
  if (!Number.isInteger(quantity) || quantity < 1) {
    showToast('Quantity must be a positive integer.', true);
    return;
  }
  try {
    const data = await postJSON('/cart/add/', { product_id: productId, quantity: quantity });
    updateCartUI(data);
    showToast('Added to cart!');
    loadRecommendations();
  } catch (err) {
    showToast(err.message, true);
    if (err.requiresLogin) {
      const nextUrl = encodeURIComponent(window.location.pathname + window.location.search);
      window.setTimeout(() => {
        window.location.href = `/login/?next=${nextUrl}`;
      }, 900);
    }
  }
}

async function updateCartItem(itemId, quantity) {
  if (!Number.isInteger(quantity)) {
    showToast('Please enter a valid whole-number quantity.', true);
    return;
  }
  if (quantity <= 0) {
    await removeCartItem(itemId);
    return;
  }
  try {
    const data = await postJSON('/cart/update/', { item_id: itemId, quantity: quantity });
    updateCartUI(data);
    showToast('Quantity updated.');
    // Refresh page to recalculate all live totals
    window.location.reload();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function removeCartItem(itemId) {
  try {
    const data = await postJSON('/cart/remove/', { item_id: itemId });
    const row = document.getElementById(`cart-row-${itemId}`);
    if (row) row.remove();
    updateCartUI(data);
    showToast('Item removed.');
    window.location.reload();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function setBudget() {
  const input = document.getElementById('budget-input');
  if (!input) return;

  const rupees = parseFloat(input.value);
  if (isNaN(rupees) || rupees < 1) {
    showToast('Please enter a valid budget amount (minimum ₹1).', true);
    return;
  }

  const budgetPaise = Math.round(rupees * 100);

  try {
    const data = await postJSON('/cart/budget/', { budget_paise: budgetPaise });
    updateCartUI(data);
    showToast('Budget updated successfully!');
    window.location.reload();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleLock(itemId) {
  try {
    const data = await postJSON('/cart/lock/', { item_id: itemId });
    updateCartUI(data);
    showToast(data.locked ? 'Item locked (protected from optimizer).' : 'Item unlocked.');
    window.location.reload();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ===================================================================
   MODULE 2 & 4: RECOMMENDATIONS & BUNDLES
   =================================================================== */
async function loadRecommendations() {
  const loadingEl = document.getElementById('recommendations-loading');
  const contentEl = document.getElementById('recommendations-content');
  const emptyEl = document.getElementById('recommendations-empty');
  const emptyMsgEl = document.getElementById('recommendations-empty-msg');
  const gridEl = document.getElementById('recommendations-grid');
  const rejectedPill = document.getElementById('rejected-stats-pill');

  if (!loadingEl || !contentEl) return;

  try {
    loadingEl.classList.remove('d-none');
    contentEl.classList.add('d-none');
    if (emptyEl) emptyEl.classList.add('d-none');

    const data = await getJSON('/recommendations/');
    loadingEl.classList.add('d-none');

    if (data.status === 'ok' && data.recommendations && data.recommendations.length > 0) {
      gridEl.innerHTML = '';
      data.recommendations.forEach((item, index) => {
        const cardHtml = `
          <div class="col">
            <div class="card h-100 rec-card p-3 d-flex flex-column justify-content-between">
              <div>
                <div class="d-flex justify-content-between align-items-start mb-2">
                  <span class="badge bg-secondary small">${item.sku}</span>
                  <span class="score-badge" title="Ranking Score: 0-100 scale">
                    Score ${item.score.toFixed(1)}
                  </span>
                </div>
                <h6 class="fw-bold mb-1">${escapeHtml(item.name)}</h6>
                <div class="text-muted small mb-2">${escapeHtml(item.category)} • ⭐ ${item.rating.toFixed(1)}</div>
                <p class="small text-muted mb-2"><i class="bi bi-info-circle me-1 text-primary"></i>${escapeHtml(item.reason)}</p>
              </div>

              <div class="mt-3 pt-2 border-top">
                <div class="d-flex justify-content-between align-items-center mb-2">
                  <span class="fw-bold fs-6 text-primary">₹${formatInr(item.price_inr)}</span>
                  <button type="button" class="btn btn-link btn-sm p-0 text-decoration-none small"
                          onclick='openScoreModal(${JSON.stringify(item.components)}, ${item.score})'>
                    View Breakdown
                  </button>
                </div>
                <button type="button" class="btn btn-outline-primary btn-sm w-100" onclick="addToCart(${item.product_id}, 1)">
                  <i class="bi bi-cart-plus me-1"></i>Add Accessory
                </button>
              </div>
            </div>
          </div>
        `;
        gridEl.insertAdjacentHTML('beforeend', cardHtml);
      });

      // Update rejected counter pill
      if (rejectedPill && data.rejected_counts) {
        const totalRejected = Object.values(data.rejected_counts).reduce((a, b) => a + b, 0);
        rejectedPill.textContent = `${totalRejected} alternatives evaluated & gated`;
      }

      contentEl.classList.remove('d-none');
    } else {
      if (emptyEl) {
        emptyMsgEl.textContent = data.message || 'No recommendations currently eligible.';
        emptyEl.classList.remove('d-none');
      }
    }

    // Load bundle suggestions
    if (data.bundles) {
      renderBundles(data.bundles);
    }
  } catch (err) {
    if (loadingEl) loadingEl.classList.add('d-none');
    if (emptyEl) {
      emptyMsgEl.textContent = `Could not load recommendations: ${err.message}`;
      emptyEl.classList.remove('d-none');
    }
  }
}

function renderBundles(bundles) {
  const bundlesGrid = document.getElementById('bundles-grid');
  const bundlesEmpty = document.getElementById('bundles-empty');
  if (!bundlesGrid) return;

  bundlesGrid.innerHTML = '';
  const bundleKeys = ['budget', 'balanced', 'premium'];
  let feasibleCount = 0;

  bundleKeys.forEach(key => {
    const b = bundles[key];
    if (b && b.feasible && b.items.length > 0) {
      feasibleCount++;
      const itemsListHtml = b.items.map(it => `
        <li class="d-flex justify-content-between align-items-center py-1 small border-bottom">
          <span>${escapeHtml(it.name)}</span>
          <span class="text-muted fw-semibold">₹${formatInr(it.price_inr)}</span>
        </li>
      `).join('');

      const encodedItems = encodeURIComponent(JSON.stringify(b.items.map(i => ({ product_id: i.product_id, quantity: 1 }))));

      const bundleCardHtml = `
        <div class="col">
          <div class="card h-100 bundle-card bundle-${key} p-3 d-flex flex-column justify-content-between shadow-sm">
            <div>
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="badge bg-dark">${key.toUpperCase()}</span>
                <span class="badge bg-success">${b.item_count} Items</span>
              </div>
              <h5 class="fw-bold mb-1">${escapeHtml(b.name)}</h5>
              <p class="small text-muted mb-3">${escapeHtml(b.description)}</p>
              <ul class="list-unstyled mb-3">
                ${itemsListHtml}
              </ul>
            </div>
            <div class="pt-2 border-top">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="text-muted small">Bundle Total:</span>
                <span class="fw-bold fs-5 text-success">₹${formatInr(b.total_price_inr)}</span>
              </div>
              <button type="button" class="btn btn-success btn-sm w-100 fw-semibold"
                      onclick="addBundleToCart('${encodedItems}')">
                <i class="bi bi-bag-plus me-1"></i>Add Entire Bundle
              </button>
            </div>
          </div>
        </div>
      `;
      bundlesGrid.insertAdjacentHTML('beforeend', bundleCardHtml);
    }
  });

  if (feasibleCount === 0 && bundlesEmpty) {
    bundlesEmpty.classList.remove('d-none');
  }
}

async function addBundleToCart(encodedItemsJson) {
  try {
    const items = JSON.parse(decodeURIComponent(encodedItemsJson));
    const data = await postJSON('/cart/bundle/add/', { bundle_items: items });
    updateCartUI(data);
    showToast('Bundle added to cart successfully!');
    window.location.reload();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ===================================================================
   MODULE 3: OPTIMIZATION PREVIEW & ACCEPTANCE
   =================================================================== */
function setOptimizationStrategy(strategy) {
  window.activeOptimizationStrategy = strategy;
  const btnMin = document.getElementById('strat-btn-min');
  const btnMax = document.getElementById('strat-btn-max');
  if (btnMin && btnMax) {
    btnMin.classList.toggle('active', strategy === 'min_changes');
    btnMax.classList.toggle('active', strategy === 'max_savings');
  }
}

async function triggerOptimizationPreview() {
  const strategy = window.activeOptimizationStrategy || 'min_changes';
  const previewCard = document.getElementById('optimizer-preview-card');
  const summaryAlert = document.getElementById('proposal-summary-alert');
  const tbody = document.getElementById('proposal-lines-tbody');
  const stratBadge = document.getElementById('proposal-strategy-badge');
  const acceptBtn = document.getElementById('btn-accept-proposal');

  try {
    showToast('Running greedy optimization engine...');
    const data = await postJSON('/cart/optimize/preview/', { strategy: strategy });
    window.activeProposal = data;

    if (previewCard) previewCard.classList.remove('d-none');
    if (stratBadge) stratBadge.textContent = strategy.replace('_', ' ');

    const changes = Array.isArray(data.changes) ? data.changes : [];
    const hasChanges = changes.length > 0;
    if (acceptBtn) {
      acceptBtn.disabled = !hasChanges;
      acceptBtn.classList.toggle('d-none', !hasChanges);
    }

    // Alert status
    if (summaryAlert) {
      if (!hasChanges && !data.feasible) {
        summaryAlert.className = 'alert alert-warning py-2 small mb-3';
        summaryAlert.textContent = data.message || 'Optimization could not produce a valid proposal for the current cart.';
        if (previewCard) previewCard.classList.remove('feasible');
      } else if (!hasChanges && data.feasible) {
        summaryAlert.className = 'alert alert-info py-2 small mb-3';
        summaryAlert.textContent = data.message || 'Your cart is already within budget. No substitutions needed.';
        if (previewCard) previewCard.classList.add('feasible');
      } else if (data.feasible) {
        summaryAlert.className = 'alert alert-success py-2 small mb-3';
        summaryAlert.innerHTML = `<strong>Feasible within budget!</strong> Estimated savings of <strong>₹${formatInr(data.total_savings_paise !== undefined ? data.total_savings_paise / 100 : data.total_savings_inr)}</strong> found.`;
        if (previewCard) previewCard.classList.add('feasible');
      } else {
        const shortfallVal = data.residual_shortfall_paise !== undefined
          ? data.residual_shortfall_paise / 100
          : (data.residual_shortfall_inr || 0);
        summaryAlert.className = 'alert alert-warning py-2 small mb-3';
        summaryAlert.innerHTML = `<strong>Partial optimization:</strong> Shortfall of <strong>₹${formatInr(shortfallVal)}</strong> remains under budget.`;
        if (previewCard) previewCard.classList.remove('feasible');
      }
    }

    // Populate lines
    if (tbody) {
      tbody.innerHTML = '';
      if (data.before_after_lines && data.before_after_lines.length > 0) {
        data.before_after_lines.forEach(line => {
          const isSub = line.status === 'substituted';
          const rowHtml = `
            <tr class="${isSub ? 'table-warning' : ''}">
              <td>
                <span class="fw-semibold">${escapeHtml(line.name_before)}</span>
                <div class="small text-muted">${escapeHtml(line.sku_before)} (qty: ${line.quantity})</div>
              </td>
              <td>₹${formatInr(line.price_before_inr)}</td>
              <td>
                ${isSub ? `<span class="fw-bold text-success">${escapeHtml(line.name_after)}</span> <span class="badge bg-secondary small">${escapeHtml(line.sku_after)}</span>` : `<span class="text-muted">${escapeHtml(line.note || 'Retained')}</span>`}
              </td>
              <td>
                ${isSub ? `<span class="badge bg-warning text-dark">Substitute</span>` : `<span class="badge bg-light text-dark border">Keep</span>`}
              </td>
              <td class="text-end fw-bold ${line.savings_inr > 0 ? 'text-success' : 'text-muted'}">
                ${line.savings_inr > 0 ? `+₹${formatInr(line.savings_inr)}` : '—'}
              </td>
            </tr>
          `;
          tbody.insertAdjacentHTML('beforeend', rowHtml);
        });
      } else {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-secondary small py-3">${escapeHtml(data.message || 'No substitutions applicable.')}</td></tr>`;
      }
    }

    // Financial totals (guard missing fields when no_budget / no_primary / multiple_primaries)
    const origTotal = data.original_total_paise !== undefined ? data.original_total_paise / 100 : (data.original_total_inr ?? 0);
    const totalSav = data.total_savings_paise !== undefined ? data.total_savings_paise / 100 : (data.total_savings_inr ?? 0);
    const newTotal = data.proposed_total_paise !== undefined ? data.proposed_total_paise / 100 : (data.proposed_total_inr ?? origTotal);

    _setText('prop-orig-total', formatInr(origTotal));
    _setText('prop-total-savings', formatInr(totalSav));
    _setText('prop-new-total', formatInr(newTotal));

    // Scroll to preview card
    if (previewCard) {
      previewCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function dismissOptimizationPreview() {
  const previewCard = document.getElementById('optimizer-preview-card');
  if (previewCard) previewCard.classList.add('d-none');
  window.activeProposal = null;
}

async function acceptActiveProposal() {
  if (!window.activeProposal) {
    showToast('No active proposal to apply.', true);
    return;
  }

  const proposalId = window.activeProposal.proposal_id;
  try {
    const data = await postJSON('/cart/optimize/accept/', { proposal_id: proposalId });
    showToast(data.message || 'Cart optimized successfully!');
    dismissOptimizationPreview();
    window.location.reload();
  } catch (err) {
    if (err.status === 409) {
      alert(`Optimization Conflict: ${err.message}\n\nPlease refresh your cart and preview again.`);
      dismissOptimizationPreview();
      window.location.reload();
    } else {
      showToast(err.message, true);
    }
  }
}

/* ===================================================================
   Explainability Modal
   =================================================================== */
function openScoreModal(components, score) {
  if (!components) return;
  _setText('modal-c-val', components.compatibility ? components.compatibility.toFixed(1) : '100.0');
  _setText('modal-p-val', components.priority ? components.priority.toFixed(1) : '0.0');
  _setText('modal-b-val', components.budget ? components.budget.toFixed(1) : '0.0');
  _setText('modal-r-val', components.rating ? components.rating.toFixed(1) : '0.0');
  _setText('modal-total-score', score ? score.toFixed(1) : '0.0');

  if (window.bootstrap && window.bootstrap.Modal) {
    const modalEl = document.getElementById('scoreModal');
    if (modalEl) {
      const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
      modal.show();
    }
  }
}

/* ===================================================================
   updateCartUI & Helper Functions
   =================================================================== */
function updateCartUI(data) {
  if (!data) return;

  const badge = document.getElementById('cart-badge');
  if (badge && data.item_count !== undefined) {
    badge.textContent = data.item_count;
    if (data.item_count > 0) {
      badge.classList.remove('d-none');
    } else {
      badge.classList.add('d-none');
    }
  }

  _setText('display-total', data.cart_total_paise !== undefined ? formatInr(data.cart_total_paise / 100) : (data.cart_total_inr !== undefined ? formatInr(data.cart_total_inr) : null));
  _setText(
    'display-budget',
    (data.budget_paise !== undefined && data.budget_paise !== null)
      ? '₹' + formatInr(data.budget_paise / 100)
      : ((data.budget_inr !== undefined && data.budget_inr !== null) ? '₹' + formatInr(data.budget_inr) : 'Not set')
  );

  const statusBadge = document.getElementById('budget-status-badge');
  const statusCode = data.budget_status || (
    data.budget_paise === null || data.budget_paise === undefined
      ? 'no_budget'
      : (data.cart_total_paise > data.budget_paise
          ? 'over_budget'
          : (data.cart_total_paise === data.budget_paise
              ? 'budget_reached'
              : (data.cart_total_paise * 10 >= data.budget_paise * 9 ? 'near_limit' : 'within_budget')))
  );
  if (statusBadge) {
    const labelMap = {
      no_budget: 'No Budget Configured',
      within_budget: 'Within Budget',
      near_limit: 'Near Budget Limit',
      budget_reached: 'Budget Reached',
      over_budget: 'Over Budget',
    };
    statusBadge.textContent = data.budget_status_label || labelMap[statusCode] || 'Budget Status';
    if (statusCode === 'over_budget') {
      statusBadge.className = 'badge bg-danger-subtle text-danger border border-danger-subtle';
    } else if (statusCode === 'near_limit' || statusCode === 'budget_reached') {
      statusBadge.className = 'badge bg-warning-subtle text-warning-emphasis border border-warning-subtle';
    } else if (statusCode === 'within_budget') {
      statusBadge.className = 'badge bg-success-subtle text-success border border-success-subtle';
    } else {
      statusBadge.className = 'badge bg-light text-secondary border';
    }
  }

  const remainEl = document.getElementById('display-remaining');
  if (remainEl && (data.remaining_paise !== undefined || data.remaining_inr !== undefined)) {
    const hasPaise = data.remaining_paise !== undefined;
    const isNull = hasPaise ? data.remaining_paise === null : data.remaining_inr === null;
    if (isNull || statusCode === 'no_budget') {
      remainEl.textContent = 'No budget limit set';
      remainEl.className = 'fw-bold text-secondary';
    } else {
      const formattedRemain = hasPaise
        ? formatInr(Math.abs(data.remaining_paise) / 100)
        : formatInr(data.remaining_inr);
      if (statusCode === 'over_budget' || data.is_over_budget) {
        remainEl.textContent = `−₹${formattedRemain} (Over Budget)`;
        remainEl.className = 'fw-bold text-danger';
      } else if (statusCode === 'budget_reached') {
        remainEl.textContent = '₹0 Remaining (Budget Reached)';
        remainEl.className = 'fw-bold text-warning-emphasis';
      } else if (statusCode === 'near_limit') {
        remainEl.textContent = `₹${formattedRemain} Remaining (Near Budget Limit)`;
        remainEl.className = 'fw-bold text-warning-emphasis';
      } else {
        remainEl.textContent = `₹${formattedRemain} Available`;
        remainEl.className = 'fw-bold text-success';
      }
    }
  }

  const meter = document.getElementById('budget-meter');
  if (meter && data.utilization_pct !== undefined) {
    const pct = data.utilization_pct === null ? 0 : Math.min(data.utilization_pct, 100);
    meter.style.width = `${pct}%`;
    meter.setAttribute('aria-valuenow', data.utilization_pct ?? 0);

    meter.classList.remove('bg-success', 'bg-warning', 'bg-danger', 'progress-safe', 'progress-caution', 'progress-danger');
    if (statusCode === 'over_budget' || data.is_over_budget) {
      meter.classList.add('progress-danger');
    } else if (statusCode === 'near_limit' || statusCode === 'budget_reached') {
      meter.classList.add('progress-caution');
    } else {
      meter.classList.add('progress-safe');
    }
  }
}

function showToast(message, isError = false) {
  const toastEl = document.getElementById('cart-toast');
  if (!toastEl) return;

  const body = document.getElementById('cart-toast-body');
  if (body) body.textContent = message;

  toastEl.classList.remove('text-bg-success', 'text-bg-danger');
  toastEl.classList.add(isError ? 'text-bg-danger' : 'text-bg-success');

  if (window.bootstrap && window.bootstrap.Toast) {
    const toast = window.bootstrap.Toast.getOrCreateInstance(toastEl, { delay: 3500 });
    toast.show();
  }
}

function _setText(id, value) {
  if (value === null || value === undefined) return;
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function formatInr(value) {
  if (value === null || value === undefined || value === '') return '';
  const cleaned = typeof value === 'string' ? value.replace(/,/g, '').trim() : value;
  const num = Number(cleaned);
  if (!Number.isFinite(num)) return String(value);
  const hasFraction = Math.round(Math.abs(num) * 100) % 100 !== 0;
  return num.toLocaleString('en-IN', {
    minimumFractionDigits: hasFraction ? 2 : 0,
    maximumFractionDigits: hasFraction ? 2 : 0,
  });
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

/* ===================================================================
   DOMContentLoaded Initialization
   =================================================================== */
document.addEventListener('DOMContentLoaded', function () {
  // Load recommendations and bundles if on cart page
  if (document.getElementById('recommendations-grid')) {
    loadRecommendations();
  }

  // Bind Add to Cart buttons
  document.querySelectorAll('.btn-add-to-cart').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      const productId = parseInt(btn.dataset.productId, 10);
      if (!isNaN(productId)) {
        addToCart(productId, 1);
      }
    });
  });
});
