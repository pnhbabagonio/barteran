/* Vendor dashboard charts + top products list. */
(function () {
  if (!document.getElementById('dailyChart')) return;
  if (typeof Chart === 'undefined') return;

  var currency = (document.body.dataset.currency || 'BRL');

  Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
  Chart.defaults.color = '#1F2937';

  var dailyChart = new Chart(document.getElementById('dailyChart').getContext('2d'), {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'Daily revenue', data: [], borderColor: '#0F766E', backgroundColor: 'rgba(15,118,110,0.15)', fill: true, tension: 0.3 }] },
    options: { responsive: true, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
  });

  var monthlyChart = new Chart(document.getElementById('monthlyChart').getContext('2d'), {
    type: 'bar',
    data: { labels: [], datasets: [{ label: 'Monthly revenue', data: [], backgroundColor: '#F59E0B' }] },
    options: { responsive: true, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
  });

  var statusChart = new Chart(document.getElementById('statusChart').getContext('2d'), {
    type: 'doughnut',
    data: { labels: [], datasets: [{ data: [], backgroundColor: ['#94A3B8','#0F766E','#F59E0B','#16A34A','#DC2626','#6366F1'] }] },
    options: { responsive: true, plugins: { legend: { position: 'bottom' } } }
  });

  function dateInputs() {
    var start = document.getElementById('start').value;
    var end = document.getElementById('end').value;
    var params = new URLSearchParams();
    if (start) params.set('start', start);
    if (end) params.set('end', end);
    return params.toString();
  }

  function fetchJson(url) {
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (!r.ok) {
          var msg = (data && data.error && data.error.message) || ('Request failed (' + r.status + ')');
          throw new Error(msg);
        }
        return data;
      });
    });
  }

  function loadAll() {
    var params = dateInputs();
    return Promise.all([
      fetchJson('/api/vendor/dashboard/daily/?' + params),
      fetchJson('/api/vendor/dashboard/monthly/'),
      fetchJson('/api/vendor/dashboard/status/'),
      fetchJson('/api/vendor/dashboard/top/')
    ]).then(function (res) {
      var daily = res[0], monthly = res[1], status = res[2], top = res[3];

      dailyChart.data.labels = daily.data.map(function (d) { return d.day; });
      dailyChart.data.datasets[0].data = daily.data.map(function (d) { return d.total; });
      dailyChart.update();

      var revenue = daily.data.reduce(function (total, item) { return total + Number(item.total || 0); }, 0);
      var orders = status.data.reduce(function (total, item) { return total + Number(item.count || 0); }, 0);
      var revenueEl = document.getElementById('summary-revenue');
      var ordersEl = document.getElementById('summary-orders');
      if (revenueEl) revenueEl.textContent = currency + ' ' + revenue.toFixed(2);
      if (ordersEl) ordersEl.textContent = orders;

      monthlyChart.data.labels = monthly.data.map(function (d) { return d.month; });
      monthlyChart.data.datasets[0].data = monthly.data.map(function (d) { return d.total; });
      monthlyChart.update();

      statusChart.data.labels = status.data.map(function (s) { return s.label; });
      statusChart.data.datasets[0].data = status.data.map(function (s) { return s.count; });
      statusChart.update();

      var list = document.getElementById('top-products');
      list.innerHTML = '';
      if (!top.data.length) {
        var empty = document.createElement('li');
        empty.className = 'text-muted small';
        empty.textContent = 'No sales yet.';
        list.appendChild(empty);
      } else {
        top.data.forEach(function (p) {
          var li = document.createElement('li');
          li.className = 'd-flex justify-content-between border-bottom py-1 small';
          var name = document.createElement('span');
          name.textContent = p.name;
          var revenue = document.createElement('strong');
          revenue.textContent = currency + ' ' + Number(p.revenue).toFixed(2);
          li.appendChild(name);
          li.appendChild(revenue);
          list.appendChild(li);
        });
      }
    });
  }

  var rangeForm = document.getElementById('range-form');
  if (rangeForm) {
    rangeForm.addEventListener('submit', function (e) {
      e.preventDefault();
      loadAll().catch(function (err) { showToast('Failed to load dashboard: ' + err.message, 'danger'); });
    });
  }

  loadAll().catch(function (err) { showToast('Failed to load dashboard: ' + err.message, 'danger'); });
})();
