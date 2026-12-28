// Holt Messwerte und amtliche Warnungen direkt beim Öffnen der Seite und danach alle 10 Minuten.
// Klappt das nicht, bleiben die zuletzt gebauten Werte stehen.
(function () {
  var S = document.currentScript.dataset, WIEN = "Europe/Vienna";
  var el = function (id) { return document.getElementById(id); };
  var zahl = function (x, n) {
    var s = x.toFixed(n);
    if (Number(s) === 0) s = s.replace("-", "");
    return s.replace(".", ",").replace("-", "\u2212");
  };
  var uhr = function (d) { return d.toLocaleTimeString("de-AT", { timeZone: WIEN, hour: "2-digit", minute: "2-digit" }); };
  var block = function (titel, z) {
    return "<section><h2>" + titel + "</h2><dl>" + z.map(function (e) {
      return "<div><dt>" + e[0] + "</dt><dd>" + e[1] + "</dd></div>";
    }).join("") + "</dl></section>";
  };
  var hole = function (url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  };

  function messwerte() {
    var j = new Date(), iso = function (d) { return d.toISOString().slice(0, 16); };
    return hole("https://dataset.api.hub.geosphere.at/v1/station/historical/tawes-v1-10min?parameters=TL,RF,RR,FFX,PRED&station_ids=" +
      S.station + "&start=" + iso(new Date(j - 864e5)) + "&end=" + iso(j)).then(function (d) {
      var p = d.features[0].properties.parameters, tl = p.TL.data, i = tl.length - 1;
      while (i >= 0 && tl[i] === null) i--;
      var zeit = new Date(d.timestamps[i]);
      if (i < 0 || j - zeit > 108e5) return;
      el("temperatur").textContent = zahl(tl[i], 1) + " °C";
      el("messzeit").textContent = "gemessen um " + uhr(zeit) + " Uhr";
      var jetzt = [], tag = [], w = function (n) { return p[n].data[i]; };
      if (w("RF") !== null) jetzt.push(["Luftfeuchte", zahl(w("RF"), 0) + " %"]);
      if (w("FFX") !== null) jetzt.push(["Windspitze", zahl(w("FFX") * 3.6, 0) + " km/h"]);
      if (w("PRED") !== null) jetzt.push(["Luftdruck auf Meereshöhe", zahl(w("PRED"), 0) + " hPa"]);
      var t = tl.filter(function (v) { return v !== null; });
      var r = p.RR.data.filter(function (v) { return v !== null && v >= 0; });
      if (t.length >= 130) tag.push(["Tiefstwert", zahl(Math.min.apply(null, t), 1) + " °C"], ["Höchstwert", zahl(Math.max.apply(null, t), 1) + " °C"]);
      if (r.length >= 130) tag.push(["Niederschlag", zahl(r.reduce(function (a, b) { return a + b; }, 0), 1) + " mm"]);
      el("messwerte").innerHTML = block("Letzte Messung (" + uhr(zeit) + " Uhr)", jetzt) + (tag.length ? block("Letzte 24 Stunden", tag) : "");
    }).catch(function () {});
  }

  // "Vor 50 Jahren" gehört immer zum heutigen Tag, auch wenn der letzte Beitrag älter ist.
  function damals() {
    var h = new Date().toLocaleDateString("sv-SE", { timeZone: WIEN }), n = Number(S.jahre);
    var tag = (Number(h.slice(0, 4)) - n) + h.slice(4);
    if (!n || el("damals").dataset.tag === tag) return;
    if (h.slice(5) === "02-29") { el("damals").innerHTML = ""; return; }
    return hole("https://dataset.api.hub.geosphere.at/v1/station/historical/klima-v2-1d?parameters=tlmax,tlmin,rr&station_ids=" +
      S.klima + "&start=" + tag + "&end=" + tag).then(function (d) {
      var p = d.features[0].properties.parameters, tief = p.tlmin.data[0], hoch = p.tlmax.data[0], rr = p.rr.data[0];
      if (typeof tief !== "number" || typeof hoch !== "number") throw new Error("keine Werte");
      var z = [["Tiefstwert", zahl(tief, 1) + " °C"], ["Höchstwert", zahl(hoch, 1) + " °C"]];
      if (typeof rr === "number" && rr >= 0) z.push(["Niederschlag", zahl(rr, 1) + " mm"]);
      else if (rr === -1 && S.trocken === "1") z.push(["Niederschlag", "keiner"]);
      var datum = new Date(tag + "T12:00:00Z").toLocaleDateString("de-AT", { timeZone: WIEN, weekday: "long", day: "numeric", month: "long", year: "numeric" });
      el("damals").innerHTML = block("Vor " + n + " Jahren", z).replace("</h2>", "</h2><p>" + datum + "</p>").replace("<section>", '<section class="damals">');
      el("damals").dataset.tag = tag;
    }).catch(function () {});
  }

  var ART = { 1: "Wind", 2: "Regen", 3: "Schnee", 4: "Glatteis", 5: "Gewitter", 6: "Hitze", 7: "Kälte" };
  var STUFE = { 1: "Gelb", 2: "Orange", 3: "Rot" }, SEITE = "https://warnungen.zamg.at";
  var wann = function (d) {
    return d.toLocaleDateString("de-AT", { timeZone: WIEN, weekday: "long", day: "numeric", month: "numeric" }) + ", " + uhr(d) + " Uhr";
  };
  function warnungen() {
    return hole("https://warnungen.zamg.at/wsapp/api/getWarningsForCoords?lat=47.96&lon=14.774&lang=de").then(function (d) {
      var ws = d.properties.warnings.map(function (w) {
        var p = w.properties, von = new Date(p.rawinfo.start * 1000), bis = new Date(p.rawinfo.end * 1000);
        if (isNaN(von) || isNaN(bis)) throw new Error("Zeit");
        return { s: Number(p.warnstufeid), a: ART[p.warntypid] || "Wetter", von: von, bis: bis };
      }).filter(function (w) { return w.bis > new Date(); }).sort(function (a, b) { return b.s - a.s || a.von - b.von; });
      el("warnungen").innerHTML = ws.map(function (w) {
        return '<div class="warnung stufe' + w.s + '"><p class="breit"><strong>Amtliche Warnung vor ' + w.a + ", Stufe " + (STUFE[w.s] || w.s) +
          "</strong> " + wann(w.von) + " bis " + wann(w.bis) + '. <a href="' + SEITE + '">Details bei GeoSphere Austria</a></p></div>';
      }).join("");
    }).catch(function () {
      // Alte Warnungen stehen lassen, aber nie eine Störung als Entwarnung zeigen.
      if (!el("warnungen").querySelector(".warnung"))
        el("warnungen").innerHTML = '<div class="warnung unklar"><p class="breit">Die amtlichen Warnungen konnten gerade nicht geladen werden. <a href="' +
          SEITE + '">Direkt bei GeoSphere Austria nachsehen</a></p></div>';
    });
  }

  var letzte = 0;
  function neu() {
    if (document.hidden || Date.now() - letzte < 54e4) return;
    letzte = Date.now();
    messwerte();
    warnungen();
    damals();
  }
  neu();
  setInterval(neu, 6e5);
  document.addEventListener("visibilitychange", neu);
})();
