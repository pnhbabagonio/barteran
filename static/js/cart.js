/* Cart quantity updates and line removal via fetch. */
(function () {
  var lines = document.getElementById('cart-lines');
  if (!lines) return;

  var currency = (document.body.dataset.currency || 'BRL');

  function money(v) { return currency + ' ' + Number(v).toFixed(2); }

  function updateRowTotals(summary) {
    var byId = {};
    (summary.items || []).forEach(function (item) {
      byId[String(item.id)] = item;
    });
    lines.querySelectorAll('tr[data-item-id]').forEach(function (row) {
      var item = byId[row.dataset.itemId];
      if (!item) {
        row.remove();
        return;
      }
      var cell = row.querySelector('.cart-line-total');
      if (cell) cell.textContent = money(item.line_total);
    });
  }

  function updateSummary(summary) {
    var totalEl = document.getElementById('cart-total');
    if (totalEl) totalEl.textContent = money(summary.total);
    updateRowTotals(summary);
    if (summary.count === 0) {
      var content = document.getElementById('cart-content');
      var empty = document.getElementById('cart-empty');
      if (content) content.hidden = true;
      if (empty) empty.hidden = false;
    }
    if (window.updateCartCount) window.updateCartCount(summary);
  }

  function send(url, body) {
    return barteranFetch(url, { method: 'POST', body: body })
      .then(function (data) {
        updateSummary(data.summary);
        return true;
      })
      .catch(function (err) {
        showToast(err.message, 'danger');
        return false;
      });
  }

  lines.querySelectorAll('.cart-qty').forEach(function (input) {
    input.dataset.lastQty = input.value;
  });

  lines.addEventListener('change', function (e) {
    if (!e.target.classList || !e.target.classList.contains('cart-qty')) return;
    var input = e.target;
    var lastQty = input.dataset.lastQty || input.defaultValue || '1';
    var qty = parseInt(input.value, 10);
    if (isNaN(qty) || qty < 0) {
      input.value = lastQty;
      showToast('Quantity must be 0 or greater.', 'danger');
      return;
    }
    input.disabled = true;
    send('/api/cart/update/', {
      item_id: parseInt(input.dataset.itemId, 10),
      quantity: qty
    }).then(function (ok) {
      input.disabled = false;
      if (ok) {
        input.dataset.lastQty = String(qty);
      } else {
        input.value = lastQty;
      }
    });
  });

  lines.addEventListener('click', function (e) {
    if (!e.target.classList || !e.target.classList.contains('cart-remove')) return;
    e.target.disabled = true;
    send('/api/cart/remove/', { item_id: parseInt(e.target.dataset.itemId, 10) })
      .then(function (ok) {
        if (ok) {
          var row = e.target.closest('tr');
          if (row) row.remove();
        } else {
          e.target.disabled = false;
        }
      });
  });
})();
