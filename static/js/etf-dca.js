/* 0050 vs 0056 monthly-investing calculator. Data is inlined in the page by
   layouts/shortcodes/etf-dca.html; nothing is fetched. simulate() must stay in step with
   scripts/etf_dca_0050_0056.py, whose `check` command compares the two. */
(function () {
  'use strict';

  function simulate(f, o) {
    var close = f.close, n = close.length, units = 0, paid = 0, cash = 0, flows = [], i;
    for (i = o.start; i < n; i++) {
      var out = 0;
      f.div.forEach(function (d) {
        if (d[0] !== i) return;
        var got = units * d[1];
        cash += got;
        if (o.reinvest) units = units * d[2] / (d[2] - d[1]);
        else out += got;
      });
      var pay = o.monthly + (i === o.start ? o.lump : 0);
      units += pay / close[i];
      paid += pay;
      flows.push(pay - out);
    }
    var value = units * close[n - 1], irr = null;
    if (n - 1 - o.start >= 12 && paid > 0) {
      var lo = -0.9, hi = 1, r = 0;
      for (i = 0; i < 100; i++) {
        r = (lo + hi) / 2;
        var fv = 0;
        for (var k = 0; k < flows.length; k++) fv = fv * (1 + r) + flows[k];
        if (fv < value) lo = r; else hi = r;
      }
      irr = Math.pow(1 + r, 12) - 1;
    }
    return { paid: paid, value: value, cash: cash, irr: irr };
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = { simulate: simulate }; return; }

  var root = document.getElementById('dca'), src = document.getElementById('dca-data');
  if (!root || !src) return;
  var D = JSON.parse(src.textContent), T = D.text, form = root.querySelector('form');
  var y0 = +D.start.slice(0, 4), m0 = +D.start.slice(5), last = D.funds['0050'].close.length - 1;
  var el = function (n) { return form.elements[n]; };
  var group = function (x) { return String(Math.floor(x + 0.5)).replace(/\B(?=(\d{3})+$)/g, ','); };
  var fill = function (s, k, v) { return s.split(k).join(v); };
  var money = function (x) { return fill(T.money, '%', group(x)); };
  var startText = function (i) {
    var m = m0 - 1 + i;
    return fill(fill(T.start, '%y', y0 + Math.floor(m / 12)), '%m', T.months[m % 12]);
  };

  function amount(name) {
    var s = el(name).value.trim();
    if (s === '' && name === 'lump') return 0;
    return /^\d{1,8}$/.test(s) ? +s : NaN;
  }

  function update() {
    var dec = el('month').options[11], lastYear = +el('year').value === y0 + Math.floor((m0 - 1 + last) / 12);
    dec.disabled = lastYear;
    if (lastYear && el('month').value === '11') el('month').value = '10';
    var o = { start: (+el('year').value - y0) * 12 + (+el('month').value) - (m0 - 1), monthly: amount('monthly'), lump: amount('lump'), reinvest: el('reinvest').checked };
    var valid = o.monthly >= 0 && o.lump >= 0 && o.monthly + o.lump > 0;
    root.querySelector('[data-dca-error]').hidden = valid;
    if (!valid) return;
    Object.keys(D.funds).forEach(function (s) {
      var r = simulate(D.funds[s], o);
      var set = function (k, v) { root.querySelector('[data-dca="' + s + '-' + k + '"]').textContent = v; };
      set('paid', money(r.paid)); set('value', money(r.value)); set('cash', money(r.cash));
      set('irr', r.irr === null ? '—' : (r.irr * 100).toFixed(1).replace('-', '−') + '%');
    });
    var parts = [];
    if (o.monthly) parts.push(fill(T.monthly, '%', money(o.monthly)));
    if (o.lump) parts.push(fill(T.lump, '%', money(o.lump)));
    var text = fill(fill(fill(T.scenario,
      '%s', startText(o.start)), '%p', parts.join(T.join)), '%d', o.reinvest ? T.reinvested : T.cash);
    root.querySelector('[data-dca-scenario]').textContent = text.charAt(0).toUpperCase() + text.slice(1);
    root.querySelector('[data-dca-value-label]').textContent = o.reinvest ? T.valueLabel : T.valueLabelCash;
    root.querySelector('[data-dca-cash-label]').textContent = o.reinvest ? T.cashLabel : T.cashLabelCash;
  }

  for (var y = y0; y <= y0 + Math.floor((m0 - 1 + last) / 12); y++) el('year').add(new Option(fill(T.year, '%', y), y));
  T.months.forEach(function (m, i) { el('month').add(new Option(fill(T.month, '%', m), i)); });
  form.addEventListener('input', update);
  form.addEventListener('submit', function (e) { e.preventDefault(); });
  form.hidden = false;
  update();
})();
