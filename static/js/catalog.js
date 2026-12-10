/* Live catalog filtering with skeleton/empty/error states. */
(function () {
  var form = document.getElementById('filter-form');
  if (!form) return;

  var grid = document.getElementById('product-grid');
  var skeleton = document.getElementById('loading-skeleton');
  var emptyState = document.getElementById('empty-state');
  var pagination = document.getElementById('pagination');
  var resultCount = document.getElementById('result-count');
  var currency = (document.body.dataset.currency || 'BRL');

  var state = { page: 1, q: '', category: '', min_price: '', max_price: '', min_rating: '' };

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    }
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function money(v) { return currency + ' ' + Number(v).toFixed(2); }

  function stars(avg) {
    var n = Math.round(avg);
    n = Math.max(0, Math.min(5, n));
    return '\u2605'.repeat(n) + '\u2606'.repeat(5 - n);
  }

  function renderCard(item) {
    var a = el('a', { href: '/catalog/' + item.slug + '/', class: 'text-decoration-none text-reset' });
    var card = el('div', { class: 'card h-100 product-card' });
    var body = el('div', { class: 'card-body' });

    var thumb = el('div', { class: 'product-thumb', 'aria-hidden': 'true' });
    thumb.appendChild(el('span', null, item.category.charAt(0).toUpperCase()));
    card.appendChild(thumb);
    body.appendChild(el('p', { class: 'product-category mb-2' }, item.category));
    body.appendChild(el('h3', { class: 'h6 card-title text-truncate', title: item.name }, item.name));
    body.appendChild(el('p', { class: 'product-price fw-bold mb-1' }, money(item.price)));

    var rating;
    if (item.avg_rating) {
      rating = el('p', { class: 'small mb-0 text-warning' }, stars(item.avg_rating) + ' ');
      rating.appendChild(el('span', { class: 'text-muted' }, '(' + item.review_count + ')'));
    } else {
      rating = el('p', { class: 'small mb-0 text-muted' }, 'No reviews yet');
    }
    body.appendChild(rating);
    body.appendChild(el('p', { class: 'small text-muted mt-2 mb-0' }, item.vendor));

    card.appendChild(body);
    a.appendChild(card);
    return a;
  }

  function load(page) {
    state.page = page || 1;
    skeleton.hidden = false;
    emptyState.hidden = true;
    grid.innerHTML = '';

    var params = new URLSearchParams();
    Object.keys(state).forEach(function (k) { if (state[k]) params.set(k, state[k]); });

    fetch('/api/catalog/filter/?' + params.toString(), { credentials: 'same-origin' })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        skeleton.hidden = true;
        if (!res.ok) throw new Error((res.data && res.data.error && res.data.error.message) || 'Failed to load catalog.');
        var data = res.data;
        renderActiveFilters();
        if (!data.items.length) {
          emptyState.hidden = false;
          resultCount.textContent = '';
          renderPagination({ page: 1, total: 0, page_size: 12, has_next: false });
          return;
        }
        data.items.forEach(function (item) {
          var col = el('div', { class: 'col-6 col-md-4' });
          col.appendChild(renderCard(item));
          grid.appendChild(col);
        });
        resultCount.textContent = data.total + ' result' + (data.total === 1 ? '' : 's');
        renderPagination(data);
      })
      .catch(function (err) {
        skeleton.hidden = true;
        emptyState.hidden = false;
        var p1 = emptyState.querySelector('p');
        var p2 = emptyState.querySelectorAll('p')[1];
        if (p1) p1.textContent = 'Something went wrong loading the catalog.';
        if (p2) p2.textContent = err.message || 'Please retry in a moment.';
      });
  }

  function renderPagination(data) {
    pagination.innerHTML = '';
    if (!data.total) return;
    var totalPages = Math.max(1, Math.ceil(data.total / data.page_size));
    for (var i = 1; i <= totalPages; i++) {
      (function (n) {
        var li = el('li', { class: 'page-item' + (n === data.page ? ' active' : '') });
        var btn = el('button', { class: 'page-link', type: 'button' }, n);
        btn.addEventListener('click', function () { load(n); });
        li.appendChild(btn);
        pagination.appendChild(li);
      })(i);
    }
  }

  function renderActiveFilters() {
    var container = document.getElementById('active-filters');
    if (!container) return;
    container.innerHTML = '';
    var labels = { q: 'Search: ', category: 'Category: ', min_price: 'From ', max_price: 'Up to ', min_rating: 'Rating: ' };
    Object.keys(labels).forEach(function (key) {
      if (!state[key]) return;
      var chip = el('button', { type: 'button', class: 'filter-chip' }, labels[key] + state[key] + ' \u00d7');
      chip.addEventListener('click', function () {
        state[key] = '';
        form.elements[key].value = '';
        load(1);
      });
      container.appendChild(chip);
    });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var fd = new FormData(form);
    ['q', 'category', 'min_price', 'max_price', 'min_rating'].forEach(function (k) {
      state[k] = (fd.get(k) || '').toString().trim();
    });
    load(1);
  });

  var resetBtn = document.getElementById('reset-filters');
  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      form.reset();
      state = { page: 1, q: '', category: '', min_price: '', max_price: '', min_rating: '' };
      load(1);
    });
  }

  var emptyReset = document.getElementById('empty-reset');
  if (emptyReset) emptyReset.addEventListener('click', function () { if (resetBtn) resetBtn.click(); });

  load(1);
})();
