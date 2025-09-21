// Stock page: accordion categories, per-product packages panel, and filtering

function applyFilters() {
  const q = (document.getElementById('search')?.value || '').toLowerCase();
  const mode = document.getElementById('filter')?.value || 'all';

  // Iterate product rows
  document.querySelectorAll('#stock-accordion tbody tr').forEach(tr => {
    if (tr.id.startsWith('panel-')) return; // ignore panels
    const name = tr.dataset.name || '';
    const low = tr.dataset.low === '1';
    const expiring = tr.dataset.expiring === '1';
    const expired = tr.dataset.expired === '1';
    const matchText = !q || name.includes(q);
    const matchFilter = (
      mode === 'all' ||
      (mode === 'low' && low) ||
      (mode === 'expiring' && expiring) ||
      (mode === 'expired' && expired)
    );
    tr.style.display = (matchText && matchFilter) ? '' : 'none';

    // Hide panel if parent hidden
    const productId = tr.id.split('-')[1];
    const panel = document.getElementById(`panel-${productId}`);
    if (panel) panel.style.display = tr.style.display;
  });

  // Hide entire empty category groups
  document.querySelectorAll('#stock-accordion details').forEach(d => {
    const anyVisible = Array.from(d.querySelectorAll('tbody tr')).some(tr => tr.style.display !== 'none');
    d.style.display = anyVisible ? '' : 'none';
  });
}

document.addEventListener('DOMContentLoaded', () => {
  const accordion = document.getElementById('stock-accordion');
  const search = document.getElementById('search');
  const filter = document.getElementById('filter');

  if (search) search.addEventListener('input', applyFilters);
  if (filter) filter.addEventListener('change', applyFilters);

  // Delegated click: per-product packages toggle
  accordion?.addEventListener('click', (e) => {
    const btn = e.target.closest('.caret-toggle');
    if (!btn) return;
    const id = btn.dataset.productId;
    const row = document.getElementById(`product-${id}`);
    if (!row) return;
    const next = row.nextElementSibling;
    if (next && next.id === `panel-${id}`) {
      next.remove();
      return;
    }

    // Start at page=1 when opening panel
    const url = `/stock/products/${id}/packages?page=1&limit=15`;
    htmx.ajax('GET', url, { target: row, swap: 'afterend' });
  });

  // Initial filter run
  applyFilters();
});


