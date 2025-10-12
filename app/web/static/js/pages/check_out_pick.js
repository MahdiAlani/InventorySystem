// Package scanning logic for Check Out Pick page
(function() {
  const table = document.getElementById('packages-table');
  const scanInput = document.getElementById('scan-input');
  const confirmBtn = document.getElementById('confirm-btn');

  function updateBtnState() {
    if (confirmBtn.disabled) {
      confirmBtn.classList.add('opacity-50', 'cursor-not-allowed');
    } else {
      confirmBtn.classList.remove('opacity-50', 'cursor-not-allowed');
    }
  }

  // Initial state
  updateBtnState();
  // Ensure Confirm reflects current rows on initial load (resume case)
  try { checkAllScanned(); } catch {}
  // No units input: allocation will be derived as min(package units, remaining required)

  // Map barcode -> row element
  const rows = {};
  const scannedBarcodes = new Set();
  table.querySelectorAll('tbody tr').forEach(tr => {
    const key = (tr.dataset.barcode || '').trim();
    if (key) rows[key] = tr;
  });

  function checkAllScanned() {
    // Enable confirm only when there are no flexible rows left to fulfill
    const pendingFlexible = table.querySelector('tbody tr[data-flexible="1"]');
    confirmBtn.disabled = !!pendingFlexible;
    updateBtnState();
  }

  function deriveProductIdForRow(row) {
    const pid = row && row.dataset ? parseInt(row.dataset.productId || row.dataset.productid || '0', 10) : 0;
    return Number.isFinite(pid) && pid > 0 ? pid : null;
  }

  async function handleScan(code) {
    // If this code already maps to a scanned row, short-circuit
    if (rows[code] && rows[code].classList.contains('scanned')) {
      toast('Already scanned', false);
      return;
    }

    // Post to server for validation/reassignment (supports flexible lines)
    const formData = new FormData();
    const form = document.getElementById('confirm-form');
    formData.append('checkout_id', form.querySelector('input[name="checkout_id"]').value);
    formData.append('barcode', code);
    // If there's at least one flexible row, include product_id and a computed units value.
    // Prefer the flexible row that matches the scanned barcode's product (parsed from barcode prefix)
    const flexibleRows = Array.from(table.querySelectorAll('tbody tr[data-flexible="1"]'));
    let pendingFlexible = null;
    if (flexibleRows.length > 0) {
      // Try to parse product id from barcode pattern: "<productId>-<lot>-<seq>"
      let pidFromCode = NaN;
      const dashIdx = code.indexOf('-');
      if (dashIdx > 0) {
        const head = code.slice(0, dashIdx);
        pidFromCode = parseInt(head, 10);
      }
      if (Number.isFinite(pidFromCode) && pidFromCode > 0) {
        pendingFlexible = flexibleRows.find(tr => deriveProductIdForRow(tr) === pidFromCode) || null;
      }
      // If not found by pid, fallback to the first flexible row
      if (!pendingFlexible) pendingFlexible = flexibleRows[0];

      const pid = deriveProductIdForRow(pendingFlexible);
      if (pid) formData.append('product_id', String(pid));

      // Compute requested units as the remaining required for this product row
      const reqd = parseInt(pendingFlexible.dataset.required || '1', 10) || 1;
      const unitsVal = Math.max(1, reqd);
      formData.append('units', String(unitsVal));
    }

    let data = {};
    try {
      const res = await fetch('/check-out/scan', { method: 'POST', body: formData });
      data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) {
        toast(data.message || 'Scan failed', false);
        return;
      }
    } catch {
      toast('Network error', false);
      return;
    }

    // Mark the row that was reserved for this scan (server returns reserved barcode) or fallback
    let row = null;
    const reserved = (data.reserved_barcode || '').trim();
    if (reserved && rows[reserved]) {
      row = rows[reserved];
    } else if (rows[code]) {
      row = rows[code];
    }
    if (!row) {
      // Prefer a pending flexible row
      row = pendingFlexible || table.querySelector('tbody tr:not(.scanned)');
    }
    if (!row) {
      toast('Nothing to scan', false);
      return;
    }
    if (row.classList.contains('scanned')) {
      toast('Already scanned', false);
      return;
    }

    // If the server reassigned a flexible line, update the row to show actual scanned barcode
    if (code && row.dataset && row.dataset.barcode !== code) {
      // Update mapping: allow lookup by the newly scanned code too
      rows[code] = row;
      // Update DOM: show the scanned code in the barcode cell and dataset
      const barcodeCell = row.querySelector('td.font-mono');
      if (barcodeCell) barcodeCell.textContent = code;
      row.dataset.barcode = code;
    }

    const statusCell = row.querySelector('.status');
    const isFlexible = row.dataset.flexible === '1';
    if (isFlexible && data && data.product_id) {
      // Convert this flexible row to a concrete package row using this scan
      const required = parseInt(row.dataset.required || '0', 10) || 0;
      const takenThisScan = Math.max(1, parseInt(String(data.allocated_units || '1'), 10));
      const remaining = Math.max(0, required - takenThisScan);

      // Update DOM to show the scanned package details
      const tds = row.children;
      const barcodeCell = row.querySelector('td.font-mono') || tds[0];
      const lotCell = tds[2];
      const qtyCell = tds[3];
      if (barcodeCell) barcodeCell.textContent = code;
      if (lotCell) lotCell.textContent = (data.lot_serial || '—');
      if (qtyCell) qtyCell.textContent = String(takenThisScan);

      // Update status and classes
      row.dataset.flexible = '0';
      delete row.dataset.required;
      row.classList.add('scanned');
      if (statusCell) {
        statusCell.textContent = 'Scanned';
        statusCell.classList.add('text-green-600');
      }

      // If there is remaining quantity to fulfill for this product, add a new flexible row
      if (remaining > 0) {
        const newRow = document.createElement('tr');
        newRow.dataset.flexible = '1';
        newRow.dataset.required = String(remaining);
        newRow.dataset.productId = String(data.product_id);
        newRow.setAttribute('data-barcode', '');

        // Build cells: Barcode | Product | Lot | Qty | Status
        const productName = (tds[1] && tds[1].textContent) || '';
        newRow.innerHTML = `
          <td class="px-2 py-1 font-mono">—</td>
          <td class="px-2 py-1">${productName}</td>
          <td class="px-2 py-1">—</td>
          <td class="px-2 py-1 text-right">${remaining}</td>
          <td class="px-2 py-1 status text-center"><span class="text-gray-500 italic">Any package</span></td>
        `;
        row.parentElement.insertBefore(newRow, row.nextSibling);
      }
    } else {
      // Concrete row (either expiring products OR already concretised non-expiring row)
      // If backend allocated additional units on this scan, reflect that in the qty cell
      const tds = row.children;
      const qtyCell = tds[3];
      const addUnits = Math.max(0, parseInt(String(data.allocated_units || '0'), 10));
      if (qtyCell && addUnits > 0) {
        const prev = parseInt((qtyCell.textContent || '0').trim(), 10) || 0;
        qtyCell.textContent = String(prev + addUnits);
      }
      row.classList.add('scanned');
      if (statusCell) {
        statusCell.textContent = 'Scanned';
        statusCell.classList.add('text-green-600');
      }
    }
    scannedBarcodes.add(code);
    toast('Package added');
    checkAllScanned();

    // Keep focus for rapid scanning
    scanInput.focus();
  }

  // Auto-focus input
  scanInput.focus();

  scanInput.addEventListener('keydown', function(e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      const val = scanInput.value.trim();
      if (val !== '') {
        handleScan(val);
      }
      scanInput.value = '';
    }
  });
})(); 