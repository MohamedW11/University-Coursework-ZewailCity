// Shared dashboard colors and chart registry
window.FWColors = {
  forest: "#1F4D3A",
  bg: "#F7F5EF",
  teal: "#1B998B",
  turquoise: "#4CC9C0",
  amber: "#F2A541",
  coral: "#E4572E",
  slate: "#5B6770",
};

window.FWCharts = window.FWCharts || {};
window.FWExportRegistry = {};

// Create and store an amCharts 5 root inside a container
window.FWCreateRoot = function (key, containerId, title) {
  window.FWDisposeRoot(key);
  const root = am5.Root.new(containerId);
  root.setThemes([am5themes_Animated.new(root)]);
  const exporting = am5plugins_exporting.Exporting.new(root, {
    filePrefix: "freshroute_" + key,
  });
  window.FWExportRegistry[key] = {
    root: root,
    exporting: exporting,
    title: title,
  };
  return root;
};

// Dispose an old chart before redrawing
window.FWDisposeRoot = function (key) {
  const entry = window.FWExportRegistry[key];
  if (entry && entry.root && !entry.root.isDisposed()) {
    entry.root.dispose();
  }
  delete window.FWExportRegistry[key];
};

// Default filter settings
const DEFAULT_FILTERS = {
  startDate: "2026-09-01",
  endDate: "2026-11-30",
  branchId: "",
  categoryId: "",
  metric: "quantity",
  window: "7",
  granularity: "day",
  showMovingAvg: true,
};

const filterState = {
  startDate: DEFAULT_FILTERS.startDate,
  endDate: DEFAULT_FILTERS.endDate,
  branchId: DEFAULT_FILTERS.branchId,
  categoryId: DEFAULT_FILTERS.categoryId,
  metric: DEFAULT_FILTERS.metric,
  window: DEFAULT_FILTERS.window,
  granularity: DEFAULT_FILTERS.granularity,
  showMovingAvg: DEFAULT_FILTERS.showMovingAvg,
};

let filterMeta = {
  branches: [],
  categories: [],
  date_bounds: { min_date: "2026-09-01", max_date: "2026-11-30", as_of_date: "2026-11-30" },
  last_refresh: "",
};

let debounceTimer = null;
let trendCache = null;

// Expose dashboard state for export.js
window.FWDashboardState = {
  state: filterState,
  getMeta: function () {
    return filterMeta;
  },
  latestSummary: null,
  latestNearExpiry: [],
  isLoading: false,
  chartsReady: false,
  getActiveFilterSummary: getActiveFilterSummary,
  buildQueryString: buildQueryString,
  setBranchFilter: setBranchFilter,
};

function fmtNumber(val, decimals) {
  if (decimals === undefined) {
    decimals = 1;
  }
  if (val === null || val === undefined || isNaN(Number(val))) {
    return "—";
  }
  return Number(val).toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function showError(msg) {
  const elError = document.getElementById("api-error-banner");
  elError.textContent = msg;
  elError.hidden = false;
}

function clearError() {
  const elError = document.getElementById("api-error-banner");
  elError.textContent = "";
  elError.hidden = true;
}

function setEmptyOverlay(chartKey, isEmpty) {
  const overlay = document.getElementById("empty-" + chartKey);
  if (overlay) {
    overlay.hidden = !isEmpty;
  }
  if (isEmpty) {
    window.FWDisposeRoot(chartKey);
  }
}

function buildQueryString(includeGranularity) {
  const params = new URLSearchParams();
  params.set("start_date", filterState.startDate);
  params.set("end_date", filterState.endDate);
  if (filterState.branchId) {
    params.set("branch_id", filterState.branchId);
  }
  if (filterState.categoryId) {
    params.set("category_id", filterState.categoryId);
  }
  params.set("metric", filterState.metric);
  params.set("window", filterState.window);
  if (includeGranularity) {
    params.set("granularity", filterState.granularity);
  }
  return params.toString();
}

function getActiveFilterSummary() {
  let branchName = "All Branches";
  for (let i = 0; i < filterMeta.branches.length; i++) {
    if (String(filterMeta.branches[i].branch_id) === String(filterState.branchId)) {
      branchName = filterMeta.branches[i].branch_name;
      break;
    }
  }

  let catName = "All Categories";
  for (let i = 0; i < filterMeta.categories.length; i++) {
    if (String(filterMeta.categories[i].category_id) === String(filterState.categoryId)) {
      catName = filterMeta.categories[i].category_name;
      break;
    }
  }

  let metricLabel = "Quantity (kg)";
  if (filterState.metric === "cost") {
    metricLabel = "Cost (USD)";
  }

  return (
    filterState.startDate +
    " to " +
    filterState.endDate +
    " | Branch: " +
    branchName +
    " | Category: " +
    catName +
    " | Metric: " +
    metricLabel +
    " | Expiry Window: <= " +
    filterState.window +
    "d"
  );
}

function updateStatusText() {
  const elActiveSummary = document.getElementById("active-filters-summary");
  const elMovingAvgLabel = document.getElementById("moving-avg-label");

  elActiveSummary.textContent = "Active filters: " + getActiveFilterSummary();

  if (filterState.granularity === "week") {
    elMovingAvgLabel.textContent = "Show moving average (4 weeks)";
  } else {
    elMovingAvgLabel.textContent = "Show moving average (7 days)";
  }

  document.getElementById("kpi-near-expiry-note").textContent =
    "as of 30 Nov 2026 (\u2264 " + filterState.window + "d)";

  let dayWord = "days";
  if (filterState.window === "1") {
    dayWord = "day";
  }
  document.getElementById("table-subtitle").textContent =
    "Batches expiring within " +
    filterState.window +
    " " +
    dayWord +
    " as of 30 Nov 2026, sorted by risk priority";
}

async function fetchJson(url) {
  const response = await fetch(url);
  let data = {};
  try {
    data = await response.json();
  } catch (e) {
    data = {};
  }
  if (!response.ok) {
    throw new Error(data.error || "Request failed (" + response.status + ") for " + url);
  }
  return data;
}

function renderKpis(summary) {
  window.FWDashboardState.latestSummary = summary;
  document.getElementById("kpi-waste-kg").textContent = fmtNumber(summary.waste_kg, 1) + " kg";
  document.getElementById("kpi-waste-cost").textContent = "$" + fmtNumber(summary.waste_cost, 2);

  if (summary.waste_rate === null) {
    document.getElementById("kpi-waste-rate").textContent = "N/A";
  } else {
    document.getElementById("kpi-waste-rate").textContent = fmtNumber(summary.waste_rate, 2) + "%";
  }

  document.getElementById("kpi-donated-kg").textContent = fmtNumber(summary.donated_kg, 1) + " kg";
  document.getElementById("kpi-near-expiry-kg").textContent = fmtNumber(summary.near_expiry_kg, 1) + " kg";
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderReviewTable(rows) {
  window.FWDashboardState.latestNearExpiry = rows;
  const tbody = document.getElementById("review-table-body");
  const countBadge = document.getElementById("table-row-count");

  if (rows.length === 1) {
    countBadge.textContent = "1 batch";
  } else {
    countBadge.textContent = rows.length + " batches";
  }

  if (rows.length === 0) {
    tbody.innerHTML =
      '<tr><td colspan="9" class="table-empty">No batches match these filters within the expiry window.</td></tr>';
    return;
  }

  let html = "";
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    let riskClass = "risk-low";
    if (r.risk === "High") {
      riskClass = "risk-high";
    } else if (r.risk === "Medium") {
      riskClass = "risk-medium";
    }

    html +=
      "<tr>" +
      '<td><span class="risk-badge ' +
      riskClass +
      '">' +
      r.risk +
      "</span></td>" +
      "<td>" +
      escapeHtml(r.branch_name) +
      "</td>" +
      "<td>" +
      escapeHtml(r.product_name) +
      "</td>" +
      "<td>#" +
      r.batch_id +
      "</td>" +
      '<td class="num">' +
      fmtNumber(r.on_hand, 2) +
      "</td>" +
      "<td>" +
      r.expiry_date +
      "</td>" +
      '<td class="num">' +
      r.days_to_expiry +
      "</td>" +
      '<td class="num">' +
      fmtNumber(r.avg_daily_sales, 2) +
      "</td>" +
      "<td>" +
      escapeHtml(r.action) +
      "</td>" +
      "</tr>";
  }

  tbody.innerHTML = html;
}

function setBranchFilter(branchId) {
  const elBranch = document.getElementById("filter-branch");
  let nextVal = "";
  if (branchId) {
    nextVal = String(branchId);
  }
  if (filterState.branchId === nextVal) {
    filterState.branchId = "";
  } else {
    filterState.branchId = nextVal;
  }
  elBranch.value = filterState.branchId;
  scheduleRefresh();
}

function hasPositiveValue(list) {
  if (!list) {
    return false;
  }
  for (let i = 0; i < list.length; i++) {
    if (list[i].value > 0) {
      return true;
    }
  }
  return false;
}

async function refreshDashboard() {
  const elLoading = document.getElementById("loading-indicator");
  clearError();
  updateStatusText();
  elLoading.hidden = false;
  window.FWDashboardState.isLoading = true;
  window.FWDashboardState.chartsReady = false;

  const qs = buildQueryString(false);
  const qsTrend = buildQueryString(true);

  try {
    // Load KPIs, chart datasets, and review table from Flask APIs
    const summary = await fetchJson("/api/summary?" + qs);
    const trend = await fetchJson("/api/waste-trend?" + qsTrend);
    const treemap = await fetchJson("/api/treemap?" + qs);
    const flow = await fetchJson("/api/food-flow?" + qs);
    const branchMap = await fetchJson("/api/branch-map?" + qs);
    const calendar = await fetchJson("/api/calendar?" + qs);
    const expiryRisk = await fetchJson("/api/expiry-risk?" + qs);
    const nearExpiry = await fetchJson("/api/near-expiry?" + qs);

    renderKpis(summary);
    renderReviewTable(nearExpiry);

    // 1. Waste Over Time chart
    trendCache = trend;
    const hasTrendData = hasPositiveValue(trend.data);
    setEmptyOverlay("trend", !hasTrendData);
    if (hasTrendData && window.FWCharts.renderTrendChart) {
      window.FWCharts.renderTrendChart("chart-trend", trend, {
        showMovingAvg: filterState.showMovingAvg,
        metric: filterState.metric,
      });
    }

    // 2. Treemap chart
    const hasTreemap = treemap.children && treemap.children.length > 0;
    setEmptyOverlay("treemap", !hasTreemap);
    if (hasTreemap && window.FWCharts.renderTreemapChart) {
      window.FWCharts.renderTreemapChart("chart-treemap", treemap, { metric: filterState.metric });
    }

    // 3. Sankey chart
    const hasSankey = flow.links && flow.links.length > 0;
    setEmptyOverlay("sankey", !hasSankey);
    if (hasSankey && window.FWCharts.renderSankeyChart) {
      window.FWCharts.renderSankeyChart("chart-sankey", flow);
    }

    // 4. Expiry Risk Bubble chart (0 to 30 days to expiry)
    const bubbleRows = [];
    for (let i = 0; i < expiryRisk.length; i++) {
      if (expiryRisk[i].days_to_expiry >= 0 && expiryRisk[i].days_to_expiry <= 30) {
        bubbleRows.push(expiryRisk[i]);
      }
    }
    setEmptyOverlay("bubble", bubbleRows.length === 0);
    if (bubbleRows.length > 0 && window.FWCharts.renderBubbleChart) {
      window.FWCharts.renderBubbleChart("chart-bubble", bubbleRows);
    }

    // 5. Branch Map chart
    const hasMap = branchMap && branchMap.length > 0;
    setEmptyOverlay("map", !hasMap);
    if (hasMap && window.FWCharts.renderMapChart) {
      let selectedId = null;
      if (filterState.branchId) {
        selectedId = Number(filterState.branchId);
      }
      window.FWCharts.renderMapChart("chart-map", branchMap, {
        metric: filterState.metric,
        selectedBranchId: selectedId,
        onSelectBranch: setBranchFilter,
      });
    }

    // 6. Calendar Heatmap chart
    const hasCalendar = hasPositiveValue(calendar);
    setEmptyOverlay("calendar", !hasCalendar);
    if (hasCalendar && window.FWCharts.renderCalendarChart) {
      window.FWCharts.renderCalendarChart("chart-calendar", calendar, { metric: filterState.metric });
    }

    window.FWDashboardState.chartsReady = true;
  } catch (err) {
    showError(err.message || "Failed to load dashboard data.");
  } finally {
    elLoading.hidden = true;
    window.FWDashboardState.isLoading = false;
  }
}

function scheduleRefresh() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(refreshDashboard, 300);
}

function bindDashboardEvents() {
  const elStart = document.getElementById("filter-start-date");
  const elEnd = document.getElementById("filter-end-date");
  const elBranch = document.getElementById("filter-branch");
  const elCategory = document.getElementById("filter-category");
  const elWindow = document.getElementById("filter-window");
  const elReset = document.getElementById("reset-filters-btn");
  const elMovingAvg = document.getElementById("toggle-moving-avg");

  elStart.addEventListener("change", function () {
    filterState.startDate = elStart.value;
    scheduleRefresh();
  });

  elEnd.addEventListener("change", function () {
    filterState.endDate = elEnd.value;
    scheduleRefresh();
  });

  elBranch.addEventListener("change", function () {
    filterState.branchId = elBranch.value;
    scheduleRefresh();
  });

  elCategory.addEventListener("change", function () {
    filterState.categoryId = elCategory.value;
    scheduleRefresh();
  });

  elWindow.addEventListener("change", function () {
    filterState.window = elWindow.value;
    scheduleRefresh();
  });

  const metricRadios = document.querySelectorAll('input[name="metric"]');
  for (let i = 0; i < metricRadios.length; i++) {
    metricRadios[i].addEventListener("change", function (e) {
      if (e.target.checked) {
        filterState.metric = e.target.value;
        scheduleRefresh();
      }
    });
  }

  const granRadios = document.querySelectorAll('input[name="granularity"]');
  for (let i = 0; i < granRadios.length; i++) {
    granRadios[i].addEventListener("change", function (e) {
      if (e.target.checked) {
        filterState.granularity = e.target.value;
        scheduleRefresh();
      }
    });
  }

  elMovingAvg.addEventListener("change", function () {
    filterState.showMovingAvg = elMovingAvg.checked;
    if (trendCache && hasPositiveValue(trendCache.data) && window.FWCharts.renderTrendChart) {
      window.FWCharts.renderTrendChart("chart-trend", trendCache, {
        showMovingAvg: filterState.showMovingAvg,
        metric: filterState.metric,
      });
    }
  });

  elReset.addEventListener("click", function () {
    filterState.startDate = DEFAULT_FILTERS.startDate;
    filterState.endDate = DEFAULT_FILTERS.endDate;
    filterState.branchId = DEFAULT_FILTERS.branchId;
    filterState.categoryId = DEFAULT_FILTERS.categoryId;
    filterState.metric = DEFAULT_FILTERS.metric;
    filterState.window = DEFAULT_FILTERS.window;
    filterState.granularity = DEFAULT_FILTERS.granularity;
    filterState.showMovingAvg = DEFAULT_FILTERS.showMovingAvg;

    elStart.value = filterState.startDate;
    elEnd.value = filterState.endDate;
    elBranch.value = "";
    elCategory.value = "";
    elWindow.value = filterState.window;
    elMovingAvg.checked = filterState.showMovingAvg;
    document.querySelector('input[name="metric"][value="quantity"]').checked = true;
    document.querySelector('input[name="granularity"][value="day"]').checked = true;
    scheduleRefresh();
  });
}

async function initDashboard() {
  bindDashboardEvents();

  const elStart = document.getElementById("filter-start-date");
  const elEnd = document.getElementById("filter-end-date");
  const elBranch = document.getElementById("filter-branch");
  const elCategory = document.getElementById("filter-category");
  const elRefreshBadge = document.getElementById("last-refresh-badge");

  try {
    filterMeta = await fetchJson("/api/filters");
    if (elRefreshBadge) {
      elRefreshBadge.textContent = "Last refresh: " + filterMeta.last_refresh;
    }

    for (let i = 0; i < filterMeta.branches.length; i++) {
      const b = filterMeta.branches[i];
      const opt = document.createElement("option");
      opt.value = b.branch_id;
      opt.textContent = b.branch_name + " (" + b.country + ")";
      elBranch.appendChild(opt);
    }

    for (let i = 0; i < filterMeta.categories.length; i++) {
      const c = filterMeta.categories[i];
      const opt = document.createElement("option");
      opt.value = c.category_id;
      opt.textContent = c.category_name;
      elCategory.appendChild(opt);
    }

    if (filterMeta.date_bounds) {
      elStart.min = filterMeta.date_bounds.min_date;
      elStart.max = filterMeta.date_bounds.max_date;
      elEnd.min = filterMeta.date_bounds.min_date;
      elEnd.max = filterMeta.date_bounds.max_date;
    }

    await refreshDashboard();
  } catch (err) {
    showError(err.message || "Could not initialize dashboard filters.");
  }
}

document.addEventListener("DOMContentLoaded", initDashboard);
