// Transaction table expand/collapse logic
function toggleDetails(id) {
  const row = document.getElementById('details-' + id);
  const icon = document.getElementById('icon-' + id);
  if (!row) return;
  row.classList.toggle('hidden');
  if (icon) {
    icon.classList.toggle('rotate-180');
  }
}

// Attach global listener once DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupToggle); 
} else {
  setupToggle();
}

function setupToggle() {
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.toggle-details');
    if (!btn) return;
    toggleDetails(btn.dataset.transactionId);
  });

  // Lines pagination within expanded panel
  document.addEventListener('click', (e) => {
    const nav = e.target.closest('[data-lines-pagination]');
    if (!nav) return;
    // Find the lines table directly preceding the nav for robustness
    const detailsTable = nav.previousElementSibling && nav.previousElementSibling.tagName === 'TABLE'
      ? nav.previousElementSibling
      : nav.closest('td')?.querySelector('table');
    if (!detailsTable) return;
    const tbody = detailsTable.querySelector('tbody');
    if (!tbody) return;
    const rows = Array.from(tbody.querySelectorAll('tr.tx-line'));
    const total = parseInt(nav.dataset.total, 10) || rows.length;
    const limit = parseInt(nav.dataset.limit, 10) || 10;
    let offset = parseInt(nav.dataset.offset, 10) || 0;

    const prev = e.target.closest('.line-page-prev');
    const next = e.target.closest('.line-page-next');
    if (!prev && !next) return;

    if (prev) offset = Math.max(0, offset - limit);
    if (next) {
      const maxStart = Math.max(0, total - limit);
      offset = Math.min(maxStart, offset + limit);
    }
    nav.dataset.offset = String(offset);

    // Show/hide rows
    rows.forEach((tr, idx) => {
      tr.classList.toggle('hidden', idx < offset || idx >= offset + limit);
    });

    // Update counters
    const start = Math.min(total, offset + 1);
    const end = Math.min(total, offset + limit);
    nav.querySelector('[data-showing-start]').textContent = String(start);
    nav.querySelector('[data-showing-end]').textContent = String(end);
    // Enable/disable buttons
    const prevBtn = nav.querySelector('.line-page-prev');
    const nextBtn = nav.querySelector('.line-page-next');
    if (prevBtn) prevBtn.disabled = offset === 0;
    if (nextBtn) nextBtn.disabled = offset + limit >= total;
  });
} 