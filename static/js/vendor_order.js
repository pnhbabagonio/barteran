/* Vendor order status buttons. */
(function () {
  var container = document.getElementById('action-buttons');
  if (!container) return;
  var orderId = container.dataset.vendorOrderId;
  var badge = document.getElementById('current-status');

  container.querySelectorAll('.status-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var status = btn.dataset.status;
      container.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
      barteranFetch('/api/vendor/orders/' + orderId + '/status/', {
        method: 'POST',
        body: { status: status }
      })
        .then(function (data) {
          if (badge) badge.textContent = btn.textContent;
          showToast('Order marked ' + data.status + '.');
        })
        .catch(function (err) {
          showToast(err.message, 'danger');
        })
        .then(function () {
          container.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
        });
    });
  });
})();
