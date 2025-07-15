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

  // Map barcode -> row element
  const rows = {};
  table.querySelectorAll('tbody tr').forEach(tr => {
    rows[tr.dataset.barcode] = tr;
  });

  function checkAllScanned() {
    const pending = table.querySelector('tbody tr:not(.scanned)');
    if (!pending) {
      confirmBtn.disabled = false;
    }
    updateBtnState();
  }

  function handleScan(code) {
    const row = rows[code];
    if (!row) {
      toast('Invalid barcode', false);
      return;
    }
    if (row.classList.contains('scanned')) {
      toast('Already scanned', false);
      return;
    }

    row.classList.add('scanned');
    row.querySelector('.status').textContent = 'Scanned';
    row.querySelector('.status').classList.add('text-green-600');
    toast('Package added');
    checkAllScanned();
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