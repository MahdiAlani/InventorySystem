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

// Excel-style filter dropdowns
function setupExcelFilters() {
  const dropdown = document.getElementById('filter-dropdown');
  if (!dropdown) return;

  let activeFilter = null;
  let currentFilterType = null;

  // Show filter dropdown
  const showFilter = (triggerBtn, filterName) => {
    const panel = document.getElementById(`filter-${filterName}`);
    if (!panel) return;

    // Hide all panels first to measure correctly
    document.querySelectorAll('.filter-panel').forEach(p => p.classList.add('hidden'));
    panel.classList.remove('hidden');
    dropdown.classList.remove('hidden');

    // Position dropdown near the trigger button using fixed positioning
    const rect = triggerBtn.getBoundingClientRect();
    
    // Get dropdown dimensions
    const dropdownHeight = dropdown.offsetHeight;
    const dropdownWidth = dropdown.offsetWidth;
    
    // Calculate position above the button
    let top = rect.top - dropdownHeight - 2;
    let left = rect.left;
    
    // Prevent overflow on the right side
    const viewportWidth = window.innerWidth;
    if (left + dropdownWidth > viewportWidth) {
      left = viewportWidth - dropdownWidth - 10; // 10px margin from edge
    }
    
    // Prevent overflow on the left side
    if (left < 10) {
      left = 10;
    }
    
    // Position dropdown
    dropdown.style.top = top + 'px';
    dropdown.style.left = left + 'px';
    
    // Focus the input
    const input = panel.querySelector('input, select');
    if (input) setTimeout(() => input.focus(), 50);

    activeFilter = filterName;
    currentFilterType = triggerBtn.dataset.filterType;
  };

  // Hide filter dropdown
  const hideFilter = () => {
    dropdown.classList.add('hidden');
    document.querySelectorAll('.filter-panel').forEach(p => p.classList.add('hidden'));
    activeFilter = null;
  };

  // Get current filter values from URL
  const getCurrentFilters = () => {
    const params = new URLSearchParams(window.location.search);
    return {
      product: params.get('product_filter') || '',
      department: params.get('department_filter') || '',
      lot: params.get('lot_filter') || '',
      user: params.get('user_filter') || '',
      type: params.get('type_filter') || '',
      status: params.get('status_filter') || '',
      startDate: params.get('start_date') || '',
      endDate: params.get('end_date') || '',
      sort: params.get('sort') || ''
    };
  };

  // Apply filters and navigate
  const applyFilters = (filterName, value) => {
    const filters = getCurrentFilters();
    const params = new URLSearchParams();

    // Preserve sort
    if (filters.sort) params.set('sort', filters.sort);

    // Update specific filter
    if (filterName === 'product' && value) params.set('product_filter', value);
    else if (filters.product && filterName !== 'product') params.set('product_filter', filters.product);

    if (filterName === 'department' && value) params.set('department_filter', value);
    else if (filters.department && filterName !== 'department') params.set('department_filter', filters.department);

    if (filterName === 'lot' && value) params.set('lot_filter', value);
    else if (filters.lot && filterName !== 'lot') params.set('lot_filter', filters.lot);

    if (filterName === 'user' && value) params.set('user_filter', value);
    else if (filters.user && filterName !== 'user') params.set('user_filter', filters.user);

    if (filterName === 'type' && value) params.set('type_filter', value);
    else if (filters.type && filterName !== 'type') params.set('type_filter', filters.type);

    if (filterName === 'status' && value) params.set('status_filter', value);
    else if (filters.status && filterName !== 'status') params.set('status_filter', filters.status);

    if (filterName === 'date') {
      const startInput = document.getElementById('filter-input-start-date');
      const endInput = document.getElementById('filter-input-end-date');
      if (startInput && startInput.value) params.set('start_date', startInput.value);
      if (endInput && endInput.value) params.set('end_date', endInput.value);
    } else {
      if (filters.startDate) params.set('start_date', filters.startDate);
      if (filters.endDate) params.set('end_date', filters.endDate);
    }

    window.location.href = '/?' + params.toString();
  };

  // Clear specific filter
  const clearFilter = (filterName) => {
    const filters = getCurrentFilters();
    const params = new URLSearchParams();

    // Preserve sort
    if (filters.sort) params.set('sort', filters.sort);

    // Keep all filters except the one being cleared
    if (filterName !== 'product' && filters.product) params.set('product_filter', filters.product);
    if (filterName !== 'department' && filters.department) params.set('department_filter', filters.department);
    if (filterName !== 'lot' && filters.lot) params.set('lot_filter', filters.lot);
    if (filterName !== 'user' && filters.user) params.set('user_filter', filters.user);
    if (filterName !== 'type' && filters.type) params.set('type_filter', filters.type);
    if (filterName !== 'status' && filters.status) params.set('status_filter', filters.status);
    if (filterName !== 'date') {
      if (filters.startDate) params.set('start_date', filters.startDate);
      if (filters.endDate) params.set('end_date', filters.endDate);
    }

    window.location.href = '/?' + (params.toString() || '');
  };

  // Filter trigger clicks
  document.querySelectorAll('.filter-trigger').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const filterName = btn.dataset.filter;
      
      if (activeFilter === filterName) {
        hideFilter();
      } else {
        showFilter(btn, filterName);
      }
    });
  });

  // Apply button clicks
  dropdown.querySelectorAll('.apply-filter').forEach(btn => {
    btn.addEventListener('click', () => {
      if (!activeFilter) return;

      const input = document.getElementById(`filter-input-${activeFilter}`);
      if (input) {
        const value = input.value.trim();
        applyFilters(activeFilter, value);
      }
    });
  });

  // Clear button clicks
  dropdown.querySelectorAll('.clear-filter').forEach(btn => {
    btn.addEventListener('click', () => {
      if (!activeFilter) return;
      clearFilter(activeFilter);
    });
  });

  // Enter key to apply
  dropdown.querySelectorAll('input, select').forEach(input => {
    input.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') {
        const applyBtn = input.closest('.filter-panel').querySelector('.apply-filter');
        if (applyBtn) applyBtn.click();
      }
    });
  });

  // Click outside to close
  document.addEventListener('click', (e) => {
    if (!dropdown.contains(e.target) && !e.target.closest('.filter-trigger')) {
      hideFilter();
    }
  });

  // Clear all filters
  const clearAllBtn = document.getElementById('clear-all-filters');
  if (clearAllBtn) {
    clearAllBtn.addEventListener('click', () => {
      const filters = getCurrentFilters();
      const params = new URLSearchParams();
      if (filters.sort) params.set('sort', filters.sort);
      window.location.href = '/?' + (params.toString() || '');
    });
  }

  // Update export link with date filters
  const updateExportLink = () => {
    const exportLink = document.getElementById('export-csv-link');
    if (!exportLink) return;
    
    const filters = getCurrentFilters();
    const params = new URLSearchParams();
    if (filters.startDate) params.set('start_date', filters.startDate);
    if (filters.endDate) params.set('end_date', filters.endDate);
    
    const baseUrl = exportLink.href.split('?')[0];
    exportLink.href = baseUrl + (params.toString() ? '?' + params.toString() : '');
  };
  
  updateExportLink();
}

// Attach global listener once DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupToggle); 
} else {
  setupToggle();
}

function setupToggle() {
  console.log('setupToggle called');
  
  // Setup Excel-style filters
  setupExcelFilters();
  
  document.addEventListener('click', (e) => {
    // Toggle details
    const btn = e.target.closest('.toggle-details');
    if (!btn) return;
    toggleDetails(btn.dataset.transactionId);
  });

  // Prevent no-op submits on transaction edit form
  window.__preventNoopTxSubmit = function (evt) {
    const form = evt.target;
    try {
      const init = JSON.parse(form.getAttribute('data-initial') || '{}');
      const userId = parseInt(form.querySelector('select[name="user_id"]').value, 10);
      const type = form.querySelector('select[name="type"]').value;
      const status = form.querySelector('select[name="status"]').value;
      const note = (form.querySelector('textarea[name="note"]').value || '').trim();
      const changed = (init.user_id !== userId) || (init.type !== type) || (init.status !== status) || ((init.note || '') !== note);
      if (!changed) {
        // Close panel row without request
        const tr = form.closest('tr');
        if (tr && tr.id.startsWith('tx-edit-')) tr.remove();
        evt.preventDefault();
        return false;
      }
    } catch (e) {
      // If anything odd happens, allow submit
    }
    return true;
  };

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

  // Single edit panel injection (prevent duplicates) – centralised handler
  document.addEventListener('click', async (e) => {
    const editBtn = e.target.closest('.tx-edit-btn');
    if (!editBtn) return;
    e.preventDefault();
    const row = editBtn.closest('tr');
    if (!row) return;
    const txId = editBtn.dataset.txId;
    const existing = row.nextElementSibling;

    // If the same panel is already open, close it
    if (existing && existing.id === `tx-edit-${txId}`) {
      existing.remove();
      return;
    }

    // Remove any other open edit panels in table
    row.parentElement.querySelectorAll('tr[id^="tx-edit-"]').forEach(n => n.remove());

    // Load via HTMX so hx-* attributes in the panel are processed automatically
    try {
      htmx.ajax('GET', `/transactions/${txId}/edit-panel`, { target: row, swap: 'afterend' });
    } catch (err) {
      console.error(err);
    }
  });
} 