// Klimaseite: zählt die Werte des laufenden Jahres beim Öffnen der Seite neu, der heutige Tag zählt mit.
// Tageswerte kommen aus klima-v2-1d. Was dort noch fehlt, wird aus den 10-Minuten-Werten gerechnet.
// Klappt das nicht, bleiben die zuletzt gebauten Werte stehen.
(function () {
  var S = document.currentScript.dataset, D = JSON.parse(S.daten), TAG = 864e5, H = 36e5;
  var API = "https://dataset.api.hub.geosphere.at/v1/station/historical/";
  var MON = "Jänner Februar März April Mai Juni Juli August September Oktober November Dezember".split(" ");
  var el = function (id) { return document.getElementById(id); };
  var ist = function (v) { return typeof v === "number"; };
  var zahl = function (x, n) { return x.toFixed(n).replace(".", ",").replace("-", "\u2212"); };
  var iso = function (t) { return new Date(t).toISOString().slice(0, 10); };
  var tg = function (t) { var d = new Date(t); return d.getUTCDate() + ". " + MON[d.getUTCMonth()]; };
  var hole = function (u) { return fetch(API + u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); };
  // Tag im Jahr ohne Schalttag
  var jahrestag = function (t) {
    var d = new Date(t), m = d.getUTCMonth(), n = d.getUTCDate();
    return Math.round((Date.UTC(2025, m, m === 1 && n === 29 ? 28 : n) - Date.UTC(2025, 0, 1)) / TAG) + 1;
  };
  var ueblich = function (tag, s) {
    for (var i = 1, V = D.verlauf; i < V.length; i++)
      if (tag <= V[i][0]) return V[i - 1][s] + (V[i][s] - V[i - 1][s]) * (tag - V[i - 1][0]) / (V[i][0] - V[i - 1][0]);
    return V[V.length - 1][s];
  };

  function auffuellen(tage, heute) {
    var jetzt = Date.now(), fehlt = tage.filter(function (t) { return t.d >= heute - 40 * TAG && !(ist(t.max) && ist(t.min) && ist(t.rr)); });
    if (!fehlt.length) return tage;
    return hole("tawes-v1-10min?parameters=TLMAX,TLMIN,RR&station_ids=" + S.station + "&start=" + iso(fehlt[0].d - TAG) + "T18:00&end=" +
      new Date(jetzt).toISOString().slice(0, 16)).then(function (a) {
      var p = a.features[0].properties.parameters, zeit = a.timestamps.map(function (x) { return +new Date(x); });
      // Klimatag: Temperatur von 18 bis 18 Uhr UTC, Niederschlag von 6 bis 6 Uhr UTC
      var fenster = function (werte, von, bis) {
        var w = werte.filter(function (v, i) { return ist(v) && zeit[i] > von && zeit[i] <= bis; });
        return w.length >= (bis > jetzt ? 1 : 130) ? w : null;
      };
      fehlt.forEach(function (t) {
        if (!ist(t.max) || !ist(t.min)) {
          var o = fenster(p.TLMAX.data, t.d - 6 * H, t.d + 18 * H), u = fenster(p.TLMIN.data, t.d - 6 * H, t.d + 18 * H);
          if (o && u) { t.max = Math.max.apply(null, o); t.min = Math.min.apply(null, u); t.mit = (t.max + t.min) / 2; }
        }
        if (!ist(t.rr)) {
          var r = fenster(p.RR.data, t.d + 6 * H, t.d + 30 * H);
          if (r) t.rr = r.reduce(function (s, v) { return s + Math.max(0, v); }, 0);
          else if (t.d === heute) t.rr = 0; // vor 7 Uhr früh zählt der Regen noch zum Vortag
        }
      });
      return tage;
    });
  }

  function zeige(tage) {
    var warm = tage.filter(function (t) { return ist(t.max) && ist(t.min) && ist(t.mit); });
    if (warm.length < 14) return;
    var n = { hitze: 0, sommer: 0, frost: 0 }, summe = 0;
    warm.forEach(function (t) { n.hitze += t.max >= 30; n.sommer += t.max >= 25; n.frost += t.min < 0; summe += t.mit; });
    Object.keys(n).forEach(function (k) {
      var z = document.querySelectorAll("#k-" + k + " div"), b = z[z.length - 1];
      b.dataset.w = n[k];
      b.querySelector("b").textContent = n[k];
      var top = Math.max.apply(null, [].map.call(z, function (e) { return Number(e.dataset.w); })) || 1;
      z.forEach(function (e) { e.querySelector("i").style.width = (e.dataset.w / top * 100).toFixed(1) + "%"; });
    });
    el("k-stand").textContent = "bis " + tg(warm[warm.length - 1].d);

    var s = el("k-jahr"), m = summe / warm.length;
    if (s && warm.length >= 350) {
      var g = Number(s.dataset.g), o = g - m / s.dataset.oben * (g - s.dataset.o);
      s.setAttribute("d", s.getAttribute("d").replace(/V[\d.]+q/, "V" + (o + 4).toFixed(1) + "q"));
      el("k-jahr-t").textContent = zahl(m, 1);
      el("k-jahr-t").setAttribute("y", (o - 8).toFixed(1));
    }
    regen(tage.filter(function (t) { return ist(t.rr); }));
    rekorde(warm, tage);
  }

  function regen(tage) {
    var linie = el("k-regen");
    if (!linie || tage.length < 14) return;
    var summe = 0, kurve = {}, L = 44, B = 622, O = 30, G = 270, oben = Number(linie.dataset.oben);
    tage.forEach(function (t) { summe += Math.max(0, t.rr); kurve[jahrestag(t.d)] = summe; });
    var alle = Object.keys(kurve).map(Number), lt = alle[alle.length - 1], ende = tage[tage.length - 1].d;
    var x = function (t) { return (L + (t - 1) / 364 * B).toFixed(1); }, y = function (v) { return (O + (oben - v) / oben * G).toFixed(1); };
    linie.setAttribute("points", alle.map(function (t) { return x(t) + "," + y(kurve[t]); }).join(" "));
    el("k-punkt").setAttribute("cx", x(lt));
    el("k-punkt").setAttribute("cy", y(summe));
    var pro = Math.round((summe / ueblich(lt, 1) - 1) * 100);
    el("k-regentext").textContent = "Bis " + tg(ende) + " sind " + zahl(summe, 0) + " mm gefallen, " +
      (pro === 0 ? "genau so viel wie üblich" : Math.abs(pro) + " % " + (pro > 0 ? "mehr" : "weniger") + " als üblich") + ".";
    document.querySelectorAll(".treffer").forEach(function (r, i) {
      var v = D.verlauf[i][0], tag = v - lt < 7 ? Math.min(v, lt) : v, wert = null;
      if (tag <= lt) { wert = 0; alle.forEach(function (t) { if (t <= tag) wert = kurve[t]; }); }
      var text = tg(Date.UTC(2025, 0, tag)) + ": " + (wert === null ? "" : S.jahr + " " + zahl(wert, 0) + " mm, ") +
        D.namen[1] + " " + zahl(ueblich(tag, 1), 0) + " mm, " + D.namen[0] + " " + zahl(ueblich(tag, 2), 0) + " mm";
      r.dataset.t = text;
      r.setAttribute("aria-label", text);
    });
  }

  function rekorde(warm, tage) {
    [[warm, "max", 1, 1, " °C"], [warm, "min", -1, 1, " °C"], [tage, "rr", 1, 0, " mm"]].forEach(function (a, i) {
      var dd = document.querySelectorAll(".rekorde dd")[i], bester = a[0].filter(function (t) { return ist(t[a[1]]); })
        .reduce(function (b, t) { return !b || (t[a[1]] - b[a[1]]) * a[2] > 0 ? t : b; }, null);
      if (!bester || (Number(bester[a[1]].toFixed(a[3])) - D.rekorde[i]) * a[2] <= 0) return;
      dd.innerHTML = zahl(bester[a[1]], a[3]) + a[4] + "<small>" + tg(bester.d) + " " + S.jahr + "</small>";
    });
  }

  function laden() {
    var heute = Date.parse(new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Vienna" }) + "T00:00Z");
    // In den ersten zwei Wochen gilt noch das alte Jahr, wie beim Bauen der Seite.
    if (iso(heute - 16 * TAG).slice(0, 4) !== S.jahr) return;
    var ende = Math.min(heute, Date.UTC(Number(S.jahr), 11, 31));
    hole("klima-v2-1d?parameters=tl_mittel,tlmax,tlmin,rr&station_ids=" + S.klima + "&start=" + S.jahr + "-01-01&end=" + iso(ende)).then(function (a) {
      var p = a.features[0].properties.parameters;
      return auffuellen(a.timestamps.map(function (z, i) {
        return { d: Date.parse(z.slice(0, 10) + "T00:00Z"), mit: p.tl_mittel.data[i], max: p.tlmax.data[i], min: p.tlmin.data[i], rr: p.rr.data[i] };
      }), heute);
    }).then(zeige).catch(function () {});
  }
  var letzte = 0;
  function neu() {
    if (document.hidden || Date.now() - letzte < 54e4) return;
    letzte = Date.now();
    laden();
  }
  neu();
  setInterval(neu, 6e5);
  document.addEventListener("visibilitychange", neu);
})();
