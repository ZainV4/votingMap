#!/usr/bin/env python3
"""
Generate index.html — self-contained interactive election map.
Uses string .replace() for the JSON payload to avoid f-string / JS brace conflicts.
"""
import json, os

with open("data/election_data.json") as f:
    data_2021 = json.load(f)

with open("data/election_data_2025.json") as f:
    data_2025 = json.load(f)

json_str_2021 = json.dumps(data_2021, separators=(",", ":"))
json_str_2025 = json.dumps(data_2025, separators=(",", ":"))

# ── HTML template — uses __DATA_2021__ and __DATA_2025__ as placeholders ─────
TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Kingston Election Map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin/>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#0f1117;--surface:#1a1d27;--surface2:#22263a;--border:#2e3250;
  --text:#e8eaf6;--text-muted:#8892b0;--accent:#5c6bc0;--radius:10px;
}
body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,sans-serif;
     height:100vh;display:flex;flex-direction:column;overflow:hidden}

#header{background:var(--surface);border-bottom:1px solid var(--border);
        padding:12px 20px;display:flex;align-items:center;gap:14px;flex-shrink:0}
#header h1{font-size:1.05rem;font-weight:700}
.subtitle{font-size:.75rem;color:var(--text-muted);margin-top:1px}
.badge{font-size:.68rem;font-weight:600;padding:2px 8px;border-radius:20px;
       background:rgba(92,107,192,.22);color:#9fa8da;border:1px solid rgba(92,107,192,.38)}
.spacer{flex:1}

#view-toggle,#year-toggle{display:flex;gap:5px}
#year-toggle{border-right:1px solid var(--border);padding-right:14px}
.toggle-btn{font-size:.73rem;font-weight:600;padding:5px 13px;border-radius:20px;
            border:1px solid var(--border);background:transparent;color:var(--text-muted);
            cursor:pointer;transition:all .15s}
.toggle-btn.active{background:var(--accent);color:#fff;border-color:var(--accent)}
.toggle-btn:hover:not(.active){background:var(--surface2);color:var(--text)}

#main{display:flex;flex:1;overflow:hidden}
#map{flex:1;min-width:0}

#sidebar{width:340px;min-width:300px;background:var(--surface);
         border-left:1px solid var(--border);display:flex;flex-direction:column;overflow:hidden}
#sidebar-inner{flex:1;overflow-y:auto;padding:16px}
#sidebar-inner::-webkit-scrollbar{width:4px}
#sidebar-inner::-webkit-scrollbar-thumb{background:var(--border);border-radius:2px}

.overview-title{font-size:.65rem;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                color:var(--text-muted);margin-bottom:12px}
.riding-summary{background:var(--surface2);border:1px solid var(--border);border-radius:var(--radius);padding:14px;margin-bottom:12px}
.panel-name{font-size:.92rem;font-weight:700;margin-bottom:10px}
.stats-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:7px;margin-bottom:12px}
.stat-box{background:var(--bg);border:1px solid var(--border);border-radius:7px;padding:9px;text-align:center}
.stat-box .val{font-size:.92rem;font-weight:700}
.stat-box .lbl{font-size:.6rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:.7px;margin-top:2px}
.sec-lbl{font-size:.62rem;font-weight:700;letter-spacing:1.3px;text-transform:uppercase;
          color:var(--text-muted);margin:14px 0 8px}

.gauge-wrap{background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:13px;margin-bottom:12px}
.gauge-pct{font-size:1.65rem;font-weight:800}
.gauge-lbl{font-size:.63rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:.7px;margin:2px 0 8px}
.gauge-track{height:7px;background:rgba(255,255,255,.07);border-radius:4px;overflow:hidden}
.gauge-fill{height:100%;border-radius:4px;transition:width .5s}
.gauge-detail{display:flex;justify-content:space-between;font-size:.67rem;color:var(--text-muted);margin-top:7px}
.gauge-detail strong{color:var(--text);font-weight:600}

.cand-row{margin-bottom:9px}
.cand-hdr{display:flex;align-items:baseline;justify-content:space-between;margin-bottom:3px}
.cand-name{font-size:.78rem;font-weight:600}
.cand-pct{font-size:.76rem;font-weight:700}
.bar-track{height:5px;background:rgba(255,255,255,.07);border-radius:3px;overflow:hidden}
.bar-fill{height:100%;border-radius:3px;transition:width .5s}
.elected-badge{font-size:.6rem;font-weight:700;padding:1px 5px;border-radius:10px;
               background:rgba(255,215,0,.15);color:#ffd700;border:1px solid rgba(255,215,0,.3);margin-left:5px}

.back-btn{display:flex;align-items:center;gap:5px;font-size:.76rem;font-weight:600;
          color:var(--text-muted);cursor:pointer;margin-bottom:14px;padding:5px 0;
          background:none;border:none;transition:color .15s}
.back-btn:hover{color:var(--text)}
.poll-name{font-size:.92rem;font-weight:700;margin-bottom:3px}
.poll-meta{font-size:.7rem;color:var(--text-muted);margin-bottom:12px}

#legend{position:absolute;bottom:28px;left:10px;z-index:1000;
        background:rgba(15,17,23,.9);backdrop-filter:blur(8px);
        border:1px solid var(--border);border-radius:var(--radius);
        padding:10px 14px;min-width:170px}
#legend-title{font-size:.62rem;font-weight:700;letter-spacing:1.1px;
              text-transform:uppercase;color:var(--text-muted);margin-bottom:8px}
.grad-row{height:10px;border-radius:5px;margin-bottom:4px}
.grad-labels{display:flex;justify-content:space-between;font-size:.62rem;color:var(--text-muted)}
.circ-size-row{display:flex;align-items:center;gap:7px;margin-top:7px;font-size:.68rem;color:var(--text-muted)}
.legend-item{display:flex;align-items:center;gap:7px;margin-bottom:5px;font-size:.72rem;font-weight:500}
.legend-swatch{width:12px;height:12px;border-radius:3px;flex-shrink:0}

.leaflet-container{background:#0f1117 !important}
.leaflet-control-zoom a{background:var(--surface)!important;color:var(--text)!important;border-color:var(--border)!important}
.leaflet-control-zoom a:hover{background:var(--surface2)!important}
.map-tooltip{background:rgba(22,26,40,.97);border:1px solid var(--border);border-radius:8px;
             padding:10px 14px;font-family:inherit;min-width:185px;box-shadow:0 8px 24px rgba(0,0,0,.6);color:var(--text)}
.tt-name{font-size:.8rem;font-weight:700;margin-bottom:5px;color:var(--text)}
.tt-row{font-size:.72rem;color:var(--text-muted);margin-bottom:2px}
.tt-row strong{color:var(--text)}
#source{font-size:.6rem;color:var(--text-muted);position:absolute;bottom:5px;right:10px;z-index:1000}
</style>
</head>
<body>

<div id="header">
  <div>
    <h1>Kingston and the Islands — Election Map</h1>
    <div class="subtitle" id="subtitle"></div>
  </div>
  <span class="badge">Elections Canada Official Data</span>
  <div class="spacer"></div>
  <div id="year-toggle">
    <button class="toggle-btn active" data-year="2021">2021</button>
    <button class="toggle-btn" data-year="2025">2025</button>
  </div>
  <div id="view-toggle">
    <button class="toggle-btn active" data-mode="turnout">&#9679; Poll Turnout</button>
    <button class="toggle-btn" data-mode="winner">&#9670; Party Results</button>
  </div>
</div>

<div id="main">
  <div id="map"></div>
  <div id="sidebar">
    <div id="sidebar-inner">
      <div id="overview"></div>
      <div id="poll-detail" style="display:none"></div>
    </div>
  </div>
</div>

<div id="legend">
  <div id="legend-title">Voter Turnout</div>
  <div id="circles-legend">
    <div class="grad-row" style="background:linear-gradient(90deg,#1565c0,#0097a7,#43a047,#c0ca33,#ff8f00)"></div>
    <div class="grad-labels"><span>20%</span><span>45%</span><span>65%</span><span>80%+</span></div>
    <div class="circ-size-row">
      <svg width="52" height="18" viewBox="0 0 52 18">
        <circle cx="6" cy="9" r="4" fill="rgba(255,255,255,.25)"/>
        <circle cx="22" cy="9" r="7" fill="rgba(255,255,255,.25)"/>
        <circle cx="42" cy="9" r="9" fill="rgba(255,255,255,.25)"/>
      </svg>
      <span>= more electors</span>
    </div>
  </div>
  <div id="winner-legend" style="display:none"></div>
</div>
<div id="source"></div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin></script>
<script>
var DATA_2021 = __DATA_2021__;
var DATA_2025 = __DATA_2025__;

var YEAR_META = {
  "2021": {
    subtitle: "44th General Election · September 20, 2021",
    source:   "Source: Elections Canada 44th GE Open Data",
    stats:    DATA_2021.stats["35044"],
    centroids: DATA_2021.poll_centroids_35044.features,
    polygons:  DATA_2021.poll_polygons_35044.features,
    geojson:   DATA_2021.geojson,
    colors:    DATA_2021.party_colors,
    short:     DATA_2021.party_short,
  },
  "2025": {
    subtitle: "45th General Election · April 28, 2025",
    source:   "Source: Elections Canada 45th GE Open Data",
    stats:    DATA_2025.stats["35046"],
    centroids: DATA_2025.poll_centroids_35046.features,
    polygons:  DATA_2025.poll_polygons_35046.features,
    geojson:   DATA_2025.geojson,
    colors:    DATA_2025.party_colors,
    short:     DATA_2025.party_short,
  }
};

var currentYear = "2021";
var PARTY_COLORS, PARTY_SHORT, STATS, CENTROIDS, PD_POLYGONS;
var elValues, minE, maxE;

function loadYearData(year) {
  var m = YEAR_META[year];
  PARTY_COLORS = m.colors;
  PARTY_SHORT  = m.short;
  STATS        = m.stats;
  CENTROIDS    = m.centroids;
  PD_POLYGONS  = m.polygons;
  elValues = CENTROIDS.map(function(f){ return f.properties.electors; });
  minE = Math.min.apply(null, elValues);
  maxE = Math.max.apply(null, elValues);
  document.getElementById("subtitle").textContent = m.subtitle;
  document.getElementById("source").textContent   = m.source;
}

function fmtNum(n){ return Number(n).toLocaleString("en-CA"); }
function fmtPct(n){ return Number(n).toFixed(1) + "%"; }

function turnoutColor(pct) {
  var stops = [
    [0,  [21, 101, 192]],
    [30, [25, 118, 210]],
    [50, [0,  151, 167]],
    [65, [67, 160,  71]],
    [75, [192, 202, 51]],
    [85, [255, 143,  0]],
  ];
  var c = Math.max(0, Math.min(100, pct));
  for (var i = 0; i < stops.length - 1; i++) {
    var t0 = stops[i][0], c0 = stops[i][1];
    var t1 = stops[i+1][0], c1 = stops[i+1][1];
    if (c >= t0 && c <= t1) {
      var r = (c - t0) / (t1 - t0);
      var rgb = c0.map(function(v,j){ return Math.round(v + (c1[j]-v)*r); });
      return "rgb(" + rgb.join(",") + ")";
    }
  }
  return "rgb(255,143,0)";
}

// ── Map ───────────────────────────────────────────────────────────────────────

var map = L.map("map", {zoomControl: true, attributionControl: false});
L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
  maxZoom: 19, subdomains: "abcd"
}).addTo(map);

var ridingBorder = null;

function buildRidingBorder(geojson) {
  if (ridingBorder) map.removeLayer(ridingBorder);
  ridingBorder = L.geoJSON(geojson, {
    style: {
      fill: false,
      color: "rgba(255,255,255,0.65)",
      weight: 2.5,
      dashArray: "7 4",
    }
  }).addTo(map);
  map.fitBounds(ridingBorder.getBounds(), {padding: [30, 30]});
}

// ── Polling district polygon layer ────────────────────────────────────────────

var pdLayer = null;
var circleLayer = null;
var selectedPdNum = null;

function pdProps(feat, mode) {
  var p = feat.properties;
  if (mode === "turnout") {
    var col = turnoutColor(p.turnout_pct);
    return {fillColor: col, fillOpacity: 0.22, color: col, weight: 0.8, opacity: 0.55};
  }
  var entries = Object.entries(p.votes_by_party || {}).sort(function(a,b){return b[1]-a[1];});
  var col2 = entries.length ? (PARTY_COLORS[entries[0][0]] || "#555") : "#555";
  return {fillColor: col2, fillOpacity: 0.28, color: col2, weight: 0.8, opacity: 0.55};
}

function buildPdLayer(mode) {
  if (pdLayer) map.removeLayer(pdLayer);
  pdLayer = L.geoJSON({type:"FeatureCollection", features: PD_POLYGONS}, {
    style: function(feat){ return pdProps(feat, mode); },
    onEachFeature: function(feat, layer) {
      var p = feat.properties;
      layer.on({
        mouseover: function(e) {
          if (p.pd_num !== selectedPdNum) {
            e.target.setStyle({fillOpacity: 0.5, weight: 1.5});
          }
        },
        mouseout: function(e) {
          if (p.pd_num !== selectedPdNum) {
            pdLayer.resetStyle(e.target);
          }
        },
        click: function() {
          selectPd(p.pd_num);
          showPollDetail(p);
        }
      });
    }
  }).addTo(map);
}

// ── Circle markers ────────────────────────────────────────────────────────────

function circleR(electors) {
  return 5 + ((electors - minE) / (maxE - minE || 1)) * 11;
}

function buildCircleLayer(mode) {
  if (circleLayer) map.removeLayer(circleLayer);
  circleLayer = L.layerGroup();
  CENTROIDS.forEach(function(feat) {
    var p = feat.properties;
    var lat = feat.geometry.coordinates[1];
    var lon = feat.geometry.coordinates[0];
    var color;
    if (mode === "turnout") {
      color = turnoutColor(p.turnout_pct);
    } else {
      var ent = Object.entries(p.votes_by_party || {}).sort(function(a,b){return b[1]-a[1];});
      color = ent.length ? (PARTY_COLORS[ent[0][0]] || "#888") : "#888";
    }
    var r = circleR(p.electors);
    var circle = L.circleMarker([lat, lon], {
      radius: r,
      fillColor: color,
      fillOpacity: 0.88,
      color: "rgba(0,0,0,0.4)",
      weight: 1,
    });
    var topEnt = Object.entries(p.votes_by_party || {}).sort(function(a,b){return b[1]-a[1];})[0] || ["?",0];
    circle.on({
      mouseover: function(e) {
        if (p.pd_num !== selectedPdNum) {
          e.target.setStyle({color:"#fff", weight:1.5, fillOpacity:1});
          e.target.bringToFront();
        }
        circle.bindTooltip(
          '<div class="map-tooltip">' +
          '<div class="tt-name">Poll ' + p.pd_num + ' · ' + p.name + '</div>' +
          '<div class="tt-row">Turnout: <strong style="color:' + color + '">' + fmtPct(p.turnout_pct) + '</strong></div>' +
          '<div class="tt-row">Voted: <strong>' + fmtNum(p.total_votes) + '</strong> / ' + fmtNum(p.electors) + ' electors</div>' +
          '<div class="tt-row">Leading: <strong style="color:' + (PARTY_COLORS[topEnt[0]]||"#888") + '">' + (PARTY_SHORT[topEnt[0]]||topEnt[0]) + '</strong></div>' +
          '</div>',
          {sticky:true, opacity:1, className:"", offset:[10,0]}
        ).openTooltip();
      },
      mouseout: function(e) {
        if (p.pd_num !== selectedPdNum) {
          e.target.setStyle({color:"rgba(0,0,0,0.4)", weight:1, fillOpacity:0.88});
        }
        circle.closeTooltip();
      },
      click: function() {
        selectPd(p.pd_num);
        showPollDetail(p);
      }
    });
    circle.addTo(circleLayer);
  });
  circleLayer.addTo(map);
}

function selectPd(pdNum) {
  selectedPdNum = pdNum;
}

// ── Mode toggle ───────────────────────────────────────────────────────────────

var currentMode = "turnout";

function applyMode(mode) {
  currentMode = mode;
  selectedPdNum = null;
  buildPdLayer(mode);
  buildCircleLayer(mode);
  showOverview();
  var isT = (mode === "turnout");
  document.getElementById("circles-legend").style.display = isT ? "" : "none";
  document.getElementById("winner-legend").style.display  = isT ? "none" : "";
  document.getElementById("legend-title").textContent = isT ? "Voter Turnout" : "Leading Party";
}

document.querySelectorAll("#view-toggle .toggle-btn").forEach(function(btn) {
  btn.addEventListener("click", function() {
    document.querySelectorAll("#view-toggle .toggle-btn").forEach(function(b){ b.classList.remove("active"); });
    btn.classList.add("active");
    applyMode(btn.dataset.mode);
  });
});

// ── Year toggle ───────────────────────────────────────────────────────────────

function switchYear(year) {
  if (year === currentYear) return;
  currentYear = year;
  loadYearData(year);
  buildRidingBorder(YEAR_META[year].geojson);
  buildWinnerLegend();
  selectedPdNum = null;
  applyMode(currentMode);
}

document.querySelectorAll("#year-toggle .toggle-btn").forEach(function(btn) {
  btn.addEventListener("click", function() {
    document.querySelectorAll("#year-toggle .toggle-btn").forEach(function(b){ b.classList.remove("active"); });
    btn.classList.add("active");
    switchYear(btn.dataset.year);
  });
});

// ── Winner legend ─────────────────────────────────────────────────────────────

function buildWinnerLegend() {
  var parties = STATS.candidates.map(function(c){ return c.party; });
  document.getElementById("winner-legend").innerHTML = parties.map(function(p) {
    return '<div class="legend-item"><div class="legend-swatch" style="background:' +
      (PARTY_COLORS[p]||"#888") + '"></div><span>' + (PARTY_SHORT[p]||p) + ' – ' + p + '</span></div>';
  }).join("");
}

// ── Sidebar: overview ─────────────────────────────────────────────────────────

function showOverview() {
  document.getElementById("poll-detail").style.display = "none";
  document.getElementById("overview").style.display = "";
  var s = STATS;
  var totalValid = s.total_valid_votes;
  var turnFill = Math.min(100, s.turnout_pct / 85 * 100).toFixed(1);

  var candRows = s.candidates.map(function(c) {
    var pct = totalValid ? (c.total_votes / totalValid * 100) : 0;
    var w = (c.total_votes / (s.candidates[0].total_votes || 1) * 100).toFixed(1);
    var col = PARTY_COLORS[c.party] || "#888";
    var eBadge = c.elected ? '<span class="elected-badge">&#10003; Elected</span>' : "";
    return '<div class="cand-row">' +
      '<div class="cand-hdr">' +
        '<div class="cand-name">' + c.name + eBadge +
          '<span style="font-size:.66rem;color:var(--text-muted);font-weight:400"> &nbsp;' + (PARTY_SHORT[c.party]||c.party) + '</span>' +
        '</div>' +
        '<div class="cand-pct" style="color:' + col + '">' + fmtPct(pct) + '</div>' +
      '</div>' +
      '<div class="bar-track"><div class="bar-fill" style="width:' + w + '%;background:' + col + '"></div></div>' +
      '<div style="font-size:.67rem;color:var(--text-muted);margin-top:2px">' + fmtNum(c.total_votes) + ' votes</div>' +
      '</div>';
  }).join("");

  var toValues = CENTROIDS.map(function(f){ return f.properties.turnout_pct; });
  var maxT = Math.max.apply(null, toValues);
  var minT = Math.min.apply(null, toValues);
  var avgT = toValues.reduce(function(a,v){ return a+v; }, 0) / toValues.length;

  var topStations = CENTROIDS.slice().sort(function(a,b){
    return b.properties.turnout_pct - a.properties.turnout_pct;
  }).slice(0, 5);

  var topRows = topStations.map(function(f) {
    var p = f.properties;
    var col = turnoutColor(p.turnout_pct);
    return '<div style="display:flex;align-items:center;gap:8px;margin-bottom:7px;cursor:pointer" onclick="zoomToPoll(' + p.pd_num + ')">' +
      '<div style="width:4px;height:30px;border-radius:2px;background:' + col + ';flex-shrink:0"></div>' +
      '<div style="flex:1;min-width:0">' +
        '<div style="font-size:.74rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Poll ' + p.pd_num + ' · ' + p.name + '</div>' +
        '<div style="font-size:.66rem;color:var(--text-muted)">' + fmtNum(p.electors) + ' electors</div>' +
      '</div>' +
      '<div style="font-size:.82rem;font-weight:700;color:' + col + '">' + fmtPct(p.turnout_pct) + '</div>' +
      '</div>';
  }).join("");

  document.getElementById("overview").innerHTML =
    '<div class="overview-title">Kingston and the Islands</div>' +

    '<div class="riding-summary">' +
      '<div class="panel-name">Riding Summary</div>' +
      '<div class="stats-grid">' +
        '<div class="stat-box"><div class="val">' + fmtNum(s.total_electors) + '</div><div class="lbl">Electors</div></div>' +
        '<div class="stat-box"><div class="val">' + fmtNum(s.total_votes) + '</div><div class="lbl">Ballots</div></div>' +
        '<div class="stat-box"><div class="val">' + fmtNum(s.total_rejected) + '</div><div class="lbl">Rejected</div></div>' +
      '</div>' +
      '<div class="gauge-wrap">' +
        '<div class="gauge-pct">' + fmtPct(s.turnout_pct) + '</div>' +
        '<div class="gauge-lbl">Voter Turnout</div>' +
        '<div class="gauge-track"><div class="gauge-fill" style="width:' + turnFill + '%;background:linear-gradient(90deg,#5c6bc0,#9fa8da)"></div></div>' +
        '<div class="gauge-detail">' +
          '<span>Valid: <strong>' + fmtNum(s.total_valid_votes) + '</strong></span>' +
          '<span>Rejected: <strong>' + fmtNum(s.total_rejected) + '</strong></span>' +
        '</div>' +
      '</div>' +
    '</div>' +

    '<div class="sec-lbl">Candidate Results</div>' +
    candRows +

    '<div class="sec-lbl">Poll Station Stats (' + CENTROIDS.length + ' stations)</div>' +
    '<div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:11px;margin-bottom:10px">' +
      '<div style="display:flex;justify-content:space-between;margin-bottom:7px;font-size:.74rem">' +
        '<span style="color:var(--text-muted)">Highest turnout</span>' +
        '<strong style="color:' + turnoutColor(maxT) + '">' + fmtPct(maxT) + '</strong></div>' +
      '<div style="display:flex;justify-content:space-between;margin-bottom:7px;font-size:.74rem">' +
        '<span style="color:var(--text-muted)">Lowest turnout</span>' +
        '<strong style="color:' + turnoutColor(minT) + '">' + fmtPct(minT) + '</strong></div>' +
      '<div style="display:flex;justify-content:space-between;font-size:.74rem">' +
        '<span style="color:var(--text-muted)">Average turnout</span>' +
        '<strong>' + fmtPct(avgT) + '</strong></div>' +
    '</div>' +

    '<div class="sec-lbl">Top 5 Highest Turnout</div>' +
    topRows +
    '<div style="margin-top:10px;font-size:.68rem;color:var(--text-muted)">Click any circle or district to see full details.</div>';
}

// ── Poll zoom helper ──────────────────────────────────────────────────────────

function zoomToPoll(pdNum) {
  var feat = CENTROIDS.find(function(f){ return f.properties.pd_num == pdNum; });
  if (!feat) return;
  var lat = feat.geometry.coordinates[1];
  var lon = feat.geometry.coordinates[0];
  map.setView([lat, lon], 14);
  selectPd(pdNum);
  showPollDetail(feat.properties);
}

// ── Sidebar: poll detail ──────────────────────────────────────────────────────

function showPollDetail(p) {
  document.getElementById("overview").style.display = "none";
  var detailEl = document.getElementById("poll-detail");
  detailEl.style.display = "";
  var color = turnoutColor(p.turnout_pct);
  var turnFill = Math.min(100, p.turnout_pct / 85 * 100).toFixed(1);
  var cands = Object.entries(p.votes_by_party || {}).sort(function(a,b){ return b[1]-a[1]; });
  var totalV = cands.reduce(function(s,e){ return s + e[1]; }, 0) || 1;
  var topV = cands.length ? cands[0][1] : 1;

  var candRows = cands.map(function(e) {
    var party = e[0], votes = e[1];
    var pct = votes / totalV * 100;
    var w = (votes / topV * 100).toFixed(1);
    var c = PARTY_COLORS[party] || "#888";
    return '<div class="cand-row">' +
      '<div class="cand-hdr">' +
        '<div class="cand-name" style="font-size:.76rem">' + (PARTY_SHORT[party]||party) + '</div>' +
        '<div class="cand-pct" style="color:' + c + '">' + fmtPct(pct) + '</div>' +
      '</div>' +
      '<div class="bar-track"><div class="bar-fill" style="width:' + w + '%;background:' + c + '"></div></div>' +
      '<div style="font-size:.67rem;color:var(--text-muted);margin-top:2px">' + fmtNum(votes) + ' votes</div>' +
      '</div>';
  }).join("");

  var stationStr = p.sub_stations.length > 1
    ? "Combined stations: " + p.sub_stations.join(", ")
    : "Station " + p.sub_stations[0];

  detailEl.innerHTML =
    '<button class="back-btn" onclick="showOverview()">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>' +
      'Riding overview' +
    '</button>' +
    '<div class="poll-name">Poll ' + p.pd_num + ' · ' + p.name + '</div>' +
    '<div class="poll-meta">' + stationStr + '</div>' +
    '<div class="gauge-wrap">' +
      '<div class="gauge-pct" style="color:' + color + '">' + fmtPct(p.turnout_pct) + '</div>' +
      '<div class="gauge-lbl">Voter Turnout</div>' +
      '<div class="gauge-track"><div class="gauge-fill" style="width:' + turnFill + '%;background:' + color + '"></div></div>' +
      '<div class="gauge-detail">' +
        '<span>Voted: <strong>' + fmtNum(p.total_votes) + '</strong></span>' +
        '<span>Electors: <strong>' + fmtNum(p.electors) + '</strong></span>' +
      '</div>' +
    '</div>' +
    '<div class="sec-lbl">Party Breakdown</div>' +
    candRows;
}

// ── Init ──────────────────────────────────────────────────────────────────────

loadYearData("2021");
buildRidingBorder(YEAR_META["2021"].geojson);
buildWinnerLegend();
applyMode("turnout");
</script>
</body>
</html>"""

html = TEMPLATE.replace("__DATA_2021__", json_str_2021).replace("__DATA_2025__", json_str_2025)

with open("index.html", "w") as f:
    f.write(html)
print(f"Wrote index.html ({os.path.getsize('index.html')//1024} KB)")
