/* Mautic outbound product-click tracking (shared by Hugo pages and static tool pages).
 *
 * Loads mtc.js + sends the page's own pageview when the page has no Mautic loader
 * yet (static pages such as /tools/), then records every click on a Gumroad /
 * product / toolkit link as a virtual pageview:
 *   page_url   = https://slashmantools.us/blog/outbound/<gumroad-permalink | data-track | label>
 *   page_title = outbound:<dest>:<utm_campaign>:<data-track | link text>
 * Mautic stores the hit under page_url (the old {url: ...} key was ignored, which
 * filed every click as a repeat pageview of the current page), so per-product
 * clicks can be read straight from page_hits.url LIKE '%/blog/outbound/%'.
 */
(function (w, d) {
  if (w.__stOutboundHook) { return; }
  w.__stOutboundHook = true;

  if (!w.mt) {
    (function (w, d, t, u, n, a, m) { w['MauticTrackingObject'] = n; w[n] = w[n] || function () { (w[n].q = w[n].q || []).push(arguments); }; a = d.createElement(t); m = d.getElementsByTagName(t)[0]; a.async = 1; a.src = u; m.parentNode.insertBefore(a, m); })(w, d, 'script', 'https://leads.slashmantools.us/mtc.js', 'mt');
    w.mt('send', 'pageview');
  }

  function param(h, k) { var m = h.match(new RegExp('[?&]' + k + '=([^&#]*)')); return m ? decodeURIComponent(m[1]) : ''; }

  d.addEventListener('click', function (e) {
    var el = e.target;
    while (el && el !== d && !(el.tagName && el.tagName.toLowerCase() === 'a')) { el = el.parentNode; }
    if (!el || !el.href) { return; }
    var h = el.href;
    if (h.indexOf('gumroad.com') === -1 && h.indexOf('/products/') === -1 && h.indexOf('/toolkit/') === -1) { return; }
    var label = (el.getAttribute('data-track') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80);
    var gm = h.match(/gumroad\.com\/l\/([^?#\/]+)/);
    var dest = gm ? gm[1] : (el.getAttribute('data-track') || label || 'product-link');
    var path = '/blog/outbound/' + encodeURIComponent(dest);
    try {
      if (w.mt) {
        w.mt('send', 'pageview', {
          page_url: 'https://slashmantools.us' + path,
          page_title: 'outbound:' + (gm ? 'gumroad:' : '') + dest + ':' + (param(h, 'utm_campaign') || 'none') + ':' + label,
          page_referrer: w.location.href,
          url: path
        });
      }
    } catch (err) { /* tracking must never block the click */ }
  }, true);
})(window, document);
