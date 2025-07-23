// Dynamic line management for Check In page
(function() {
  const body = document.getElementById('lines-body');
  const tmpl = document.getElementById('line-template');
  const addBtn = document.getElementById('add-line');

  function addRow() {
    body.appendChild(tmpl.content.cloneNode(true));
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
    }
  });

  // --------------------------------------------------
  // Print & Confirm logic
  // --------------------------------------------------
  const printBtn = document.getElementById('print-btn');
  const confirmBtn = document.getElementById('confirm-btn');
  const form       = document.getElementById('checkin-form');
  const batchInput = document.getElementById('batch-id');

  function updateConfirmState() {
    if (!confirmBtn) return;
    if (confirmBtn.disabled) {
      confirmBtn.classList.add('opacity-50', 'cursor-not-allowed');
    } else {
      confirmBtn.classList.remove('opacity-50', 'cursor-not-allowed');
    }
  }

  // Initial state
  updateConfirmState();

  async function doPrint() {
    if (!form) return;

    const data = new FormData(form);

    try {
      const resp = await fetch('/check-in/print', { method: 'POST', body: data });
      if (!resp.ok) {
        window.toast('Failed to generate labels', false);
        return;
      }

      // Extract batch ID so we can reference it later if needed
      const batchId = resp.headers.get('X-Batch-Id');
      if (batchId) {
        batchInput.value = batchId;
      }

      const blob = await resp.blob();
      const url  = URL.createObjectURL(blob);

      // Open the PDF in a new window and trigger print once it loads
      const win = window.open(url, '_blank');
      if (win) {
        win.addEventListener('load', () => {
          win.focus();
          win.print();
        });
      }

      window.toast('Labels ready – print dialog opened');

      // Enable confirm
      confirmBtn.disabled = false;
      updateConfirmState();
    } catch (err) {
      console.error(err);
      window.toast('Unexpected error generating labels', false);
    }
  }

  if (printBtn) {
    printBtn.addEventListener('click', doPrint);
  }

  if (confirmBtn) {
    confirmBtn.addEventListener('click', (e) => {
      e.preventDefault();
      window.location.href = '/';
    });
  }
})(); 