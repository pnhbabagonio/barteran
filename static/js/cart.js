/* Cart quantity updates and line removal via fetch. */
(function () {
  var lines = document.getElementById('cart-lines');
  if (!lines) return;

  var currency = (document.body.dataset.currency || 'BRL');

  function money(v) { return currency + ' ' + Number(v).toFixed(2); }

  function updateSummary(summary) {
    var totalEl = document.getElementById('cart-total');
    if (totalEl) totalEl.textContent = money(summary.total);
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

  lines.addEventListener('change', function (e) {
    if (!e.target.classList || !e.target.classList.contains('cart-qty')) return;
    var qty = parseInt(e.target.value, 10);
    if (isNaN(qty) || qty < 0) return;
    send('/api/cart/update/', {
      item_id: parseInt(e.target.dataset.itemId, 10),
      quantity: qty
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
