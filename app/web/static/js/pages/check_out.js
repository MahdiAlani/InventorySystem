// Dynamic line management for Check Out page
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
})(); 