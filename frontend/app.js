/* Air-quality dashboard logic.
 *
 * Pure helpers (prettifyCity, pm25Level, paramLevel, cardModel) are unit-tested
 * with node; the DOM/rendering/polling code only runs in a browser. No build step.
 */

(function () {
  "use strict";

  // WHO 24-hour guideline thresholds, in µg/m³. [green<=, amber<=] ; above = red.
  // Only applied when a reading's unit is µg/m³ (gas readings in ppm are shown uncoloured).
  var THRESHOLDS_UGM3 = {
    pm25: [15, 35],
    pm10: [45, 75],
    no2: [25, 50],
    o3: [100, 160],
  };

  // Insert spaces before internal capitals: "NewYork" -> "New York".
  function prettifyCity(key) {
    if (!key) return "";
    return String(key).replace(/([a-z0-9])([A-Z])/g, "$1 $2");
  }

  // Classify a value against a [green, amber] threshold pair.
  function levelFor(value, pair) {
    if (value === null || value === undefined || isNaN(value)) return "none";
    if (value <= pair[0]) return "green";
    if (value <= pair[1]) return "amber";
    return "red";
  }

  // PM2.5 level (always µg/m³).
  function pm25Level(value) {
    return levelFor(value, THRESHOLDS_UGM3.pm25);
  }

  // Level for an arbitrary parameter; only coloured when the unit is µg/m³ and a
  // threshold exists for that parameter — otherwise "none" (neutral).
  function paramLevel(parameter, value, unit) {
    var pair = THRESHOLDS_UGM3[parameter];
    if (!pair || unit !== "µg/m³") return "none";
    return levelFor(value, pair);
  }

  // Build the view model for one city card from a latest.json city entry.
  function cardModel(cityKey, cityObj) {
    var pm = (cityObj && cityObj.parameters && cityObj.parameters.pm25) || null;
    var value = pm ? pm.value : null;
    return {
      cityKey: cityKey,
      city: prettifyCity(cityKey),
      stationName: (cityObj && cityObj.location_name) || "—",
      country: (cityObj && cityObj.country) || "",
      pm25: value,
      unit: pm ? pm.unit : null,
      measuredAt: pm ? pm.measured_at : null,
      level: pm25Level(value),
    };
  }

  var api = {
    THRESHOLDS_UGM3: THRESHOLDS_UGM3,
    prettifyCity: prettifyCity,
    levelFor: levelFor,
    pm25Level: pm25Level,
    paramLevel: paramLevel,
    cardModel: cardModel,
  };

  // Export for node-based unit tests.
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }

  // ---- Browser-only rendering + polling ----------------------------------
  if (typeof document === "undefined") return;

  var REFRESH_MS = 60000;

  function fmtValue(v, unit) {
    if (v === null || v === undefined) return "—";
    return v + (unit ? " " + unit : "");
  }

  function renderCards(feed) {
    var grid = document.getElementById("city-grid");
    var cities = (feed && feed.cities) || {};
    var keys = Object.keys(cities).sort();
    grid.innerHTML = "";
    keys.forEach(function (key) {
      var m = cardModel(key, cities[key]);
      var card = document.createElement("div");
      card.className = "card level-" + m.level;
      card.innerHTML =
        '<div class="card-city"></div>' +
        '<div class="card-value"></div>' +
        '<div class="card-meta"></div>';
      card.querySelector(".card-city").textContent = m.city;
      card.querySelector(".card-value").textContent =
        m.pm25 === null ? "no data" : fmtValue(m.pm25, m.unit);
      card.querySelector(".card-meta").textContent =
        m.stationName + (m.measuredAt ? " · " + m.measuredAt : "");
      grid.appendChild(card);
    });
    if (keys.length === 0) {
      grid.innerHTML = '<p class="empty">No data yet.</p>';
    }
  }

  function renderTable(feed) {
    var cities = (feed && feed.cities) || {};
    var keys = Object.keys(cities).sort();
    var params = {};
    keys.forEach(function (k) {
      var ps = (cities[k].parameters) || {};
      Object.keys(ps).forEach(function (p) { params[p] = true; });
    });
    var paramList = Object.keys(params).sort();

    var thead = "<tr><th>City</th>" +
      paramList.map(function (p) { return "<th>" + p + "</th>"; }).join("") + "</tr>";
    var rows = keys.map(function (k) {
      var ps = cities[k].parameters || {};
      var cells = paramList.map(function (p) {
        var d = ps[p];
        if (!d) return '<td class="level-none">—</td>';
        var lvl = paramLevel(p, d.value, d.unit);
        return '<td class="level-' + lvl + '">' + fmtValue(d.value, d.unit) + "</td>";
      }).join("");
      return "<tr><th>" + prettifyCity(k) + "</th>" + cells + "</tr>";
    }).join("");

    document.getElementById("metrics-table").innerHTML = thead + rows;
  }

  function setStatus(text, isError) {
    var el = document.getElementById("status");
    el.textContent = text;
    el.className = isError ? "status error" : "status";
  }

  function configuredUrl() {
    var url = (typeof CONFIG !== "undefined" && CONFIG.dataUrl) || "";
    if (!url || url.indexOf("REPLACE") !== -1) return null;
    return url;
  }

  function refresh() {
    var url = configuredUrl();
    if (!url) {
      setStatus("Dashboard not configured — set CONFIG.dataUrl in config.js.", true);
      return;
    }
    fetch(url, { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (feed) {
        renderCards(feed);
        renderTable(feed);
        setStatus("Updated " + (feed.generated_at || new Date().toISOString()));
      })
      .catch(function (err) {
        setStatus("Failed to load feed: " + err.message, true);
      });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.getElementById("toggle-metrics");
    btn.addEventListener("click", function () {
      var wrap = document.getElementById("metrics-wrap");
      var hidden = wrap.hasAttribute("hidden");
      if (hidden) {
        wrap.removeAttribute("hidden");
        btn.textContent = "Hide metrics";
      } else {
        wrap.setAttribute("hidden", "");
        btn.textContent = "Show all metrics";
      }
    });
    refresh();
    setInterval(refresh, REFRESH_MS);
  });
})();
