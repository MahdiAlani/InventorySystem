// Dynamic line management for Check In page
(function() {
  const body = document.getElementById('lines-body');
  const tmpl = document.getElementById('line-template');
  const addBtn = document.getElementById('add-line');
  const form = document.getElementById('checkin-form');
  const printBtn = document.getElementById('print-btn');
  const printUrl = '/check-in/print';

  function addRow() {
    body.appendChild(tmpl.content.cloneNode(true));
    checkFormValidity();
  }

  function checkFormValidity() {
    const rows = body.querySelectorAll('tr');
    let allValid = rows.length > 0;
    
    // Check each row for required fields
    rows.forEach(row => {
      const productSelect = row.querySelector('select[name="product_id"]');
      const quantityInput = row.querySelector('input[name="quantity"]');
      const locationSelect = row.querySelector('select[name="storage_location_id"]');
      
      if (!productSelect?.value || !quantityInput?.value || !locationSelect?.value) {
        allValid = false;
      }
    });
    
    // Update button state
    if (allValid) {
      printBtn.disabled = false;
      printBtn.className = 'rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[#0d3849] cursor-pointer border border-[#11485B]';
    } else {
      printBtn.disabled = true;
      printBtn.className = 'rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm cursor-not-allowed border border-[#11485B]';
    }
  }

  // initial row
  addRow();

  addBtn.addEventListener('click', addRow);

  document.addEventListener('click', function(e) {
    if (e.target.closest('.remove-line')) {
      const tr = e.target.closest('tr');
      tr.remove();
      if (body.children.length === 0) {
        addRow();
      }
      checkFormValidity();
    }
  });

  // Check validity when inputs change
  document.addEventListener('change', function(e) {
    if (e.target.matches('select[name="product_id"], input[name="quantity"], select[name="storage_location_id"]')) {
      checkFormValidity();
    }
  });

  document.addEventListener('input', function(e) {
    if (e.target.matches('input[name="quantity"]')) {
      checkFormValidity();
    }
  });

// Ensure at least one row exists before submitting
form.addEventListener('submit', async function(e) {
  // Let browser validate required fields first
  if (!form.checkValidity()) {
    return; // Let browser show validation popups
  }

  const rows = body.querySelectorAll('tr');
  if (rows.length === 0) {
    e.preventDefault();
    addRow();
    window.toast('Please add at least one item to check in.', false);
    return;
  }

  // Intercept default submit so we can show a toast after printing
  e.preventDefault();

  try {
    const res = await fetch(printUrl, { method: 'POST', body: new FormData(form) });
    if (!res.ok) {
      window.toast('Check in failed', false);
      return;
    }

    // Open the returned PDF in a new tab
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank');

    // Show success then redirect after 3 seconds (handled by app.js)
    window.toast('Check in successful. Labels printing.', true, '/');
  } catch {
    window.toast('Network error. Try again.', false);
  }
});
})(); 