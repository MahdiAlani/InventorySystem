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

// Setup date filters for transactions export
function setupTransactionDateFilters() {
  console.log(4)
  const exportContainer = document.querySelector('a[href*="transactions.csv"]')?.closest('div');
  if (!exportContainer) {
    console.log('Export container not found');
    return;
  }
  
  const startDateInput = exportContainer.querySelector('[data-date-start]');
  const endDateInput = exportContainer.querySelector('[data-date-end]');
  const exportLink = exportContainer.querySelector('[data-export-link]');
  
  if (!startDateInput || !endDateInput || !exportLink) {
    console.log('Date inputs or export link not found', { startDateInput, endDateInput, exportLink });
    return;
  }
  
  const updateExportLink = () => {
    console.log(5)
    const baseUrl = exportLink.href.split('?')[0];
    const params = new URLSearchParams();
    
    if (startDateInput.value) {
      params.set('start_date', startDateInput.value);
    }
    if (endDateInput.value) {
      params.set('end_date', endDateInput.value);
    }
    
    exportLink.href = baseUrl + (params.toString() ? '?' + params.toString() : '');
  };
  
  const filterTransactionTable = () => {
    console.log(6)
    const table = exportContainer.closest('.relative')?.querySelector('table');
    if (!table) return;
    
    const rows = table.querySelectorAll('tbody tr:not([id^="details-"])');
    
    rows.forEach(row => {
      let shouldShow = true;
      
      // Date is in the 5th column (index 4) - zero-based
      const dateCell = row.children[4];
      
      if (dateCell && (startDateInput.value || endDateInput.value)) {
        const dateText = dateCell.textContent.trim();
        if (dateText && dateText !== '-' && dateText !== '') {
          try {
            // Parse the date format 'YYYY-MM-DD HH:MM'
            const datePart = dateText.split(' ')[0]; // Get just the date part
            const cellDate = new Date(datePart);
            if (!isNaN(cellDate.getTime())) {
              if (startDateInput.value) {
                const startDate = new Date(startDateInput.value);
                if (cellDate < startDate) shouldShow = false;
              }
              if (endDateInput.value) {
                const endDate = new Date(endDateInput.value);
                endDate.setHours(23, 59, 59, 999); // End of day
                if (cellDate > endDate) shouldShow = false;
              }
            }
          } catch (e) {
            // If date parsing fails, show the row
          }
        }
      }
      
      // Get transaction ID from the row to find corresponding details row
      const transactionId = row.querySelector('[data-transaction-id]')?.dataset.transactionId;
      const detailsRow = transactionId ? document.getElementById(`details-${transactionId}`) : null;
      
      row.style.display = shouldShow ? '' : 'none';
      if (detailsRow) {
        detailsRow.style.display = shouldShow ? '' : 'none';
      }
    });
  };
  
  startDateInput.addEventListener('change', () => {
    console.log('Start date changed:', startDateInput.value);
    updateExportLink();
    filterTransactionTable();
  });
  
  endDateInput.addEventListener('change', () => {
    console.log('End date changed:', endDateInput.value);
    updateExportLink();
    filterTransactionTable();
  });
}

// Attach global listener once DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupToggle); 
} else {
  setupToggle();
}

function setupToggle() {
  console.log('setupToggle called');
  // Setup date filters for transactions
  setupTransactionDateFilters();
  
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