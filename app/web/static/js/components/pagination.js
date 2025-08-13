// Generic client-side table pagination.
// Works with a <nav data-pagination> placed immediately after the target <table>.
// The nav reads/updates data-limit, data-offset, and derives rows from the preceding table's tbody.
// It ignores panel rows whose id starts with "panel-" and keeps them in sync with the visibility of their parent row.

function getBaseRows(table) {
  const allRows = Array.from(table.querySelectorAll('tbody tr'));
  return allRows.filter(tr => !(tr.id && tr.id.startsWith('panel-')));
}

function getVisibleBaseRows(table) {
	return getBaseRows(table).filter(tr => tr.style.display !== 'none');
}

function isFilterVisible(tr) {
	// Treat missing flag as visible (default state before any filter applied)
	return tr.dataset.filterHidden !== 'true';
}

function getFilteredBaseRows(table) {
	return getBaseRows(table).filter(isFilterVisible);
}

function applyPage(nav) {
  // Find the table this nav controls
  let table = nav.previousElementSibling && nav.previousElementSibling.tagName === 'TABLE'
    ? nav.previousElementSibling
    : nav.closest('div')?.querySelector('table');
  if (!table) return;

	const limit = parseInt(nav.dataset.limit, 10) || 20;
  let offset = parseInt(nav.dataset.offset, 10) || 0;

	// Determine eligible rows based on current filter visibility (not pagination visibility)
	const filteredRows = getFilteredBaseRows(table);
	const total = filteredRows.length;
	// Clamp offset to valid page start
	const maxStart = Math.max(0, total - limit);
	offset = Math.max(0, Math.min(offset, maxStart));
  nav.dataset.offset = String(offset);
  nav.dataset.total = String(total);

  // Hide/show rows according to pagination window
  const startIdx = offset;
  const endIdx = offset + limit;
	const allBaseRows = getBaseRows(table);
	// Build a fast lookup for index among filtered rows
	const indexMap = new Map();
	filteredRows.forEach((tr, i) => indexMap.set(tr, i));
	allBaseRows.forEach((tr) => {
		if (!isFilterVisible(tr)) {
      const panel = tr.nextElementSibling;
      if (panel && panel.id && panel.id.startsWith('panel-')) panel.style.display = 'none';
      return;
    }
		const pos = indexMap.get(tr);
    const show = pos >= startIdx && pos < endIdx;
    tr.style.display = show ? '' : 'none';
    const panel = tr.nextElementSibling;
    if (panel && panel.id && panel.id.startsWith('panel-')) {
      panel.style.display = show ? '' : 'none';
    }
  });

  // Update counters
  const start = total === 0 ? 0 : Math.min(total, offset + 1);
  const end = Math.min(total, offset + limit);
  const startEl = nav.querySelector('[data-showing-start]');
  const endEl = nav.querySelector('[data-showing-end]');
  const totalEl = nav.querySelector('[data-total]');
  if (startEl) startEl.textContent = String(start);
  if (endEl) endEl.textContent = String(end);
  if (totalEl) totalEl.textContent = String(total);

  // Enable/disable buttons
  const prevBtn = nav.querySelector('.page-prev');
  const nextBtn = nav.querySelector('.page-next');
	if (prevBtn) prevBtn.disabled = offset === 0;
	if (nextBtn) nextBtn.disabled = offset + limit >= total;
}

function setupAllPaginations() {
  // Initialize all paginations present on the page
  document.querySelectorAll('[data-pagination]').forEach(nav => {
    // Ensure dataset defaults
    if (!nav.dataset.limit) nav.dataset.limit = '20';
    if (!nav.dataset.offset) nav.dataset.offset = '0';
    applyPage(nav);
  });
}

// Handle prev/next clicks
document.addEventListener('click', (e) => {
  const nav = e.target.closest('[data-pagination]');
  if (!nav) return;
  const limit = parseInt(nav.dataset.limit, 10) || 20;
  let offset = parseInt(nav.dataset.offset, 10) || 0;

  const prev = e.target.closest('.page-prev');
  const next = e.target.closest('.page-next');
  if (!prev && !next) return;
  e.preventDefault();

  if (prev) offset = Math.max(0, offset - limit);
  if (next) offset = offset + limit;
  nav.dataset.offset = String(offset);
  applyPage(nav);
});

// Re-apply on filter changes dispatched by filter.js
document.addEventListener('table:filter-applied', (e) => {
  // Find nearest table and its sibling pagination navs
  const table = e.target.closest('table');
  if (!table) return;
  const nav = table.nextElementSibling && table.nextElementSibling.hasAttribute('data-pagination')
    ? table.nextElementSibling
    : null;
  if (!nav) return;
  // Reset to first page upon filtering
  nav.dataset.offset = '0';
  applyPage(nav);
});

// Re-apply on client-side sorting
document.addEventListener('table:sorted', (e) => {
  const table = e.target.closest('table');
  if (!table) return;
  const nav = table.nextElementSibling && table.nextElementSibling.hasAttribute('data-pagination')
    ? table.nextElementSibling
    : null;
  if (!nav) return;
  // Keep current offset but re-evaluate visibility window
  applyPage(nav);
});

// Re-apply when HTMX swaps table content (e.g., product lots tbody)
document.addEventListener('htmx:afterSwap', (e) => {
  const target = e.target;
  if (!target) return;
  // If a tbody inside a table was swapped, find its table and adjacent nav
  if (target.tagName === 'TBODY') {
    const table = target.closest('table');
    if (!table) return;
    const nav = table.nextElementSibling && table.nextElementSibling.hasAttribute('data-pagination')
      ? table.nextElementSibling
      : null;
    if (nav) {
      // reset to page 1 and apply
      nav.dataset.offset = '0';
      applyPage(nav);
    }
  }
});

// Initialize on DOM ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupAllPaginations);
} else {
  setupAllPaginations();
}


