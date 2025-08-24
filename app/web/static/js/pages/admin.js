import { setupFilter } from '../components/filter.js';
// Prevent submitting admin inline edit panels when nothing changed
window.__preventNoopPanelSubmit = function (evt) {
  const form = evt.target;
  try {
    const init = JSON.parse(form.getAttribute('data-initial') || '{}');
    const getValue = (name) => {
      const el = form.querySelector(`[name="${name}"]`);
      if (!el) return undefined;
      if (el.type === 'checkbox') return el.checked;
      return (el.value || '').trim();
    };
    let changed = false;
    for (const key of Object.keys(init)) {
      const initialVal = init[key];
      const currentVal = getValue(key);
      // Coerce numeric strings to numbers for fair comparison
      const normalize = (v) => {
        if (typeof v === 'boolean') return v;
        if (v === null || v === undefined) return '';
        const n = Number(v);
        return Number.isFinite(n) && String(v).trim() !== '' ? n : String(v).trim();
      };
      if (normalize(initialVal) !== normalize(currentVal)) {
        changed = true;
        break;
      }
    }
    if (!changed) {
      const tr = form.closest('tr');
      if (tr && tr.id && tr.id.startsWith('panel-')) tr.remove();
      evt.preventDefault();
      return false;
    }
  } catch (e) {
    // If parsing fails, allow submit
  }
  return true;
};
// Admin page tabs and inline panel handling

function updateActiveTab(targetTab) {
  const tabs = document.querySelectorAll('[data-tab]');
  const tabContents = document.querySelectorAll('[data-tab-content]');

  tabs.forEach(t => {
    t.classList.remove('bg-[#11485B]', 'text-white', 'border-[#11485B]');
    t.classList.add('text-gray-500');
    t.setAttribute('aria-selected', 'false');
    t.tabIndex = -1;
  });

  const active = document.querySelector(`[data-tab="${targetTab}"]`);
  if (active) {
    active.classList.add('bg-[#11485B]', 'text-white', 'border-[#11485B]');
    active.classList.remove('text-gray-500');
    active.setAttribute('aria-selected', 'true');
    active.tabIndex = 0;
  }

  tabContents.forEach(content => {
    const match = content.getAttribute('data-tab-content') === targetTab;
    content.classList.toggle('hidden', !match);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  const tabs = document.querySelectorAll('[data-tab]');
  if (tabs && tabs.length > 0) {
    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        const targetTab = tab.getAttribute('data-tab');
        updateActiveTab(targetTab);
        history.replaceState(null, '', `#${targetTab}`);
      });
    });
  }

  // Initialize by URL hash or default to first tab
  const initial = location.hash ? location.hash.substring(1) : (tabs[0]?.getAttribute('data-tab'));
  if (initial) updateActiveTab(initial);

  // Inline editing functionality (stock page pattern)
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.caret-toggle');
    if (!btn) return;

    const type = btn.dataset.type;
    const id = btn.dataset.id;
    const row = document.getElementById(`${type}-${id}`);
    if (!row) return;

    const next = row.nextElementSibling;
    if (next && next.id === `panel-${type}-${id}`) {
      next.remove();
      return;
    }

    // Load the edit panel
    const pluralMap = {
      category: 'categories',
      department: 'departments',
    };
    const plural = pluralMap[type] || `${type}s`;
    htmx.ajax('GET', `/admin/${plural}/${id}/panel`, { target: row, swap: 'afterend' })
      .then(() => {
        // Try initialize Tagify for any inputs within the inserted panel row
        try {
          const inserted = row.nextElementSibling;
          if (inserted) window.initTagifyEmailInputs && window.initTagifyEmailInputs(inserted);
        } catch (_) {}
      });
  });

  // Per-tab filters
  // No toggle: inputs always visible

  // Users
  setupFilter({
    container: document.getElementById('users-table'),
    searchInput: document.querySelector('[data-search-scope="users"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="user-"]',
    predicate: (tr, q) => {
      const cells = tr.querySelectorAll('td');
      const text = Array.from(cells).map(td => td.textContent.toLowerCase()).join(' ');
      return !q || text.includes(q);
    },
  });

  // Products
  setupFilter({
    container: document.getElementById('products-table'),
    searchInput: document.querySelector('[data-search-scope="products"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="product-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const sku = tr.children[1]?.textContent.toLowerCase() || '';
      const supplier = tr.children[2]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || sku.includes(q) || supplier.includes(q);
    },
  });

  // Categories
  setupFilter({
    container: document.getElementById('categories-table'),
    searchInput: document.querySelector('[data-search-scope="categories"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="category-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      return !q || name.includes(q);
    },
  });

  // Departments
  setupFilter({
    container: document.getElementById('departments-table'),
    searchInput: document.querySelector('[data-search-scope="departments"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="department-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const emails = tr.children[1]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || emails.includes(q);
    },
  });

  // Locations
  setupFilter({
    container: document.getElementById('locations-table'),
    searchInput: document.querySelector('[data-search-scope="locations"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="location-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const desc = tr.children[1]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || desc.includes(q);
    },
  });

  // UOMs
  setupFilter({
    container: document.getElementById('uoms-table'),
    searchInput: document.querySelector('[data-search-scope="uoms"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="uom-"]', 
    predicate: (tr, q) => {
      const label = tr.children[0]?.textContent.toLowerCase() || '';
      return !q || label.includes(q);
    },
  });


  // Packages
  setupFilter({
    container: document.getElementById('packages-table'),
    searchInput: document.querySelector('[data-search-scope="packages"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="package-"]',
    predicate: (tr, q) => {
      const barcode = tr.children[0]?.textContent.toLowerCase() || '';
      const lot = tr.children[1]?.textContent.toLowerCase() || '';
      const product = tr.children[2]?.textContent.toLowerCase() || '';
      const location = tr.children[3]?.textContent.toLowerCase() || '';
      const units = tr.children[4]?.textContent.toLowerCase() || '';
      const status = tr.children[5]?.textContent.toLowerCase() || '';
      const exp = tr.children[6]?.textContent.toLowerCase() || '';
      if (!q) return true;
      return [barcode, lot, product, location, units, status, exp].some(t => t.includes(q));
    },
  });

  // Handle reprint label button clicks
  document.addEventListener('click', (e) => {
    const reprintButton = e.target.closest('button[id^="reprint-package-"]');
    if (reprintButton) {
      e.preventDefault(); // Prevent the default button action (form submission)
      // Extract package ID from the button's ID (e.g., "reprint-package-123")
      const packageId = reprintButton.id.replace('reprint-package-', '');
      if (packageId) {
        const pdfUrl = `/api/packages/${packageId}/label`; // Construct URL with /api prefix
        window.open(pdfUrl, '_blank', 'noopener noreferrer');
      }
    }
  });
});


