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

window.FWCreateRoot = function (key, containerId, title) {
  window.FWDisposeRoot(key);
  const root = am5.Root.new(containerId);
  root.setThemes([am5themes_Animated.new(root)]);
  const exporting = am5plugins_exporting.Exporting.new(root, {
    filePrefix: "freshroute_" + key,
  });
  window.FWExportRegistry[key] = { root, exporting, title };
  return root;
};


window.FWDisposeRoot = function (key) {
  const entry = window.FWExportRegistry[key];
  if (entry && entry.root && !entry.root.isDisposed()) {
    entry.root.dispose();
  }
  delete window.FWExportRegistry[key];
};

(function () {
  const DEFAULTS = {
    startDate: "2026-09-01",
    endDate: "2026-11-30",
    branchId: "",
    categoryId: "",
    metric: "quantity",
    window: "7",
    granularity: "day",
    showMovingAvg: true,
  };

  const state = { ...DEFAULTS };

  let filterMeta = {
    branches: [],
    categories: [],
    date_bounds: { min_date: "2026-09-01", max_date: "2026-11-30", as_of_date: "2026-11-30" },
    last_refresh: "",
  };

  // Cached latest responses for PDF export
  window.FWDashboardState = {
    state,
    getMeta: () => filterMeta,
    latestSummary: null,
    latestNearExpiry: [],
    isLoading: false,
    chartsReady: false,
    getActiveFilterSummary,
    buildQueryString,
    setBranchFilter,
  };

  let debounceTimer = null;
  let trendCache = null;

  // DOM references
  const elStart = document.getElementById("filter-start-date");
  const elEnd = document.getElementById("filter-end-date");
  const elBranch = document.getElementById("filter-branch");
  const elCategory = document.getElementById("filter-category");
  const elWindow = document.getElementById("filter-window");
  const elReset = document.getElementById("reset-filters-btn");
  const elMovingAvg = document.getElementById("toggle-moving-avg");
  const elMovingAvgLabel = document.getElementById("moving-avg-label");
  const elActiveSummary = document.getElementById("active-filters-summary");
  const elLoading = document.getElementById("loading-indicator");
  const elError = document.getElementById("api-error-banner");
  const elRefreshBadge = document.getElementById("last-refresh-badge");

  function fmtNumber(val, decimals = 1) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString(undefined, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function showError(msg) {
    elError.textContent = msg;
    elError.hidden = false;
  }

  function clearError() {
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

  function buildQueryString(includeGranularity = false) {
    const params = new URLSearchParams();
    params.set("start_date", state.startDate);
    params.set("end_date", state.endDate);
    if (state.branchId) params.set("branch_id", state.branchId);
    if (state.categoryId) params.set("category_id", state.categoryId);
    params.set("metric", state.metric);
    params.set("window", state.window);
    if (includeGranularity) {
      params.set("granularity", state.granularity);
    }
    return params.toString();
  }

  function getActiveFilterSummary() {
    const branchObj = filterMeta.branches.find((b) => String(b.branch_id) === String(state.branchId));
    const catObj = filterMeta.categories.find((c) => String(c.category_id) === String(state.categoryId));
    const branchName = branchObj ? branchObj.branch_name : "All Branches";
    const catName = catObj ? catObj.category_name : "All Categories";
    const metricLabel = state.metric === "cost" ? "Cost (USD)" : "Quantity (kg)";
    return `${state.startDate} to ${state.endDate} | Branch: ${branchName} | Category: ${catName} | Metric: ${metricLabel} | Expiry Window: <= ${state.window}d`;
  }

  function updateStatusText() {
    elActiveSummary.textContent = "Active filters: " + getActiveFilterSummary();
    elMovingAvgLabel.textContent =
      state.granularity === "week" ? "Show moving average (4 weeks)" : "Show moving average (7 days)";
    document.getElementById("kpi-near-expiry-note").textContent =
      `as of 30 Nov 2026 (\u2264 ${state.window}d)`;
    document.getElementById("table-subtitle").textContent =
      `Batches expiring within ${state.window} day${state.window === "1" ? "" : "s"} as of 30 Nov 2026, sorted by risk priority`;
  }

  async function fetchJson(url) {
    const res = await fetch(url);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status}) for ${url}`);
    }
    return data;
  }

  function renderKpis(summary) {
    window.FWDashboardState.latestSummary = summary;
    document.getElementById("kpi-waste-kg").textContent = `${fmtNumber(summary.waste_kg, 1)} kg`;
    document.getElementById("kpi-waste-cost").textContent = `$${fmtNumber(summary.waste_cost, 2)}`;
    document.getElementById("kpi-waste-rate").textContent =
      summary.waste_rate === null ? "N/A" : `${fmtNumber(summary.waste_rate, 2)}%`;
    document.getElementById("kpi-donated-kg").textContent = `${fmtNumber(summary.donated_kg, 1)} kg`;
    document.getElementById("kpi-near-expiry-kg").textContent = `${fmtNumber(summary.near_expiry_kg, 1)} kg`;
  }

  function renderReviewTable(rows) {
    window.FWDashboardState.latestNearExpiry = rows;
    const tbody = document.getElementById("review-table-body");
    const countBadge = document.getElementById("table-row-count");
    countBadge.textContent = `${rows.length} batch${rows.length === 1 ? "" : "es"}`;

    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="9" class="table-empty">No batches match these filters within the expiry window.</td></tr>';
      return;
    }

    const html = rows
      .map((r) => {
        const riskClass = r.risk === "High" ? "risk-high" : r.risk === "Medium" ? "risk-medium" : "risk-low";
        return `
          <tr>
            <td><span class="risk-badge ${riskClass}">${r.risk}</span></td>
            <td>${escapeHtml(r.branch_name)}</td>
            <td>${escapeHtml(r.product_name)}</td>
            <td>#${r.batch_id}</td>
            <td class="num">${fmtNumber(r.on_hand, 2)}</td>
            <td>${r.expiry_date}</td>
            <td class="num">${r.days_to_expiry}</td>
            <td class="num">${fmtNumber(r.avg_daily_sales, 2)}</td>
            <td>${escapeHtml(r.action)}</td>
          </tr>
        `;
      })
      .join("");
    tbody.innerHTML = html;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setBranchFilter(branchId) {
    const nextVal = branchId ? String(branchId) : "";
    state.branchId = state.branchId === nextVal ? "" : nextVal;
    elBranch.value = state.branchId;
    scheduleRefresh();
  }

  async function refreshDashboard() {
    clearError();
    updateStatusText();
    elLoading.hidden = false;
    window.FWDashboardState.isLoading = true;
    window.FWDashboardState.chartsReady = false;

    const qs = buildQueryString(false);
    const qsTrend = buildQueryString(true);

    try {
      const [summary, trend, treemap, flow, branchMap, calendar, expiryRisk, nearExpiry] =
        await Promise.all([
          fetchJson(`/api/summary?${qs}`),
          fetchJson(`/api/waste-trend?${qsTrend}`),
          fetchJson(`/api/treemap?${qs}`),
          fetchJson(`/api/food-flow?${qs}`),
          fetchJson(`/api/branch-map?${qs}`),
          fetchJson(`/api/calendar?${qs}`),
          fetchJson(`/api/expiry-risk?${qs}`),
          fetchJson(`/api/near-expiry?${qs}`),
        ]);

      renderKpis(summary);
      renderReviewTable(nearExpiry);

      // 1. Waste Over Time
      trendCache = trend;
      const hasTrendData = trend.data && trend.data.some((d) => d.value > 0);
      setEmptyOverlay("trend", !hasTrendData);
      if (hasTrendData && window.FWCharts.renderTrendChart) {
        window.FWCharts.renderTrendChart("chart-trend", trend, {
          showMovingAvg: state.showMovingAvg,
          metric: state.metric,
        });
      }

      // 2. Treemap
      const hasTreemap = treemap.children && treemap.children.length > 0;
      setEmptyOverlay("treemap", !hasTreemap);
      if (hasTreemap && window.FWCharts.renderTreemapChart) {
        window.FWCharts.renderTreemapChart("chart-treemap", treemap, { metric: state.metric });
      }

      // 3. Sankey
      const hasSankey = flow.links && flow.links.length > 0;
      setEmptyOverlay("sankey", !hasSankey);
      if (hasSankey && window.FWCharts.renderSankeyChart) {
        window.FWCharts.renderSankeyChart("chart-sankey", flow);
      }

      // 4. Expiry Risk Bubble (0-30 days to expiry)
      const bubbleRows = expiryRisk.filter((r) => r.days_to_expiry >= 0 && r.days_to_expiry <= 30);
      setEmptyOverlay("bubble", bubbleRows.length === 0);
      if (bubbleRows.length > 0 && window.FWCharts.renderBubbleChart) {
        window.FWCharts.renderBubbleChart("chart-bubble", bubbleRows);
      }

      // 5. Branch Map (always shows all branches)
      setEmptyOverlay("map", !branchMap || branchMap.length === 0);
      if (branchMap && branchMap.length > 0 && window.FWCharts.renderMapChart) {
        window.FWCharts.renderMapChart("chart-map", branchMap, {
          metric: state.metric,
          selectedBranchId: state.branchId ? Number(state.branchId) : null,
          onSelectBranch: setBranchFilter,
        });
      }

      // 6. Calendar Heatmap
      const hasCalendar = calendar && calendar.some((d) => d.value > 0);
      setEmptyOverlay("calendar", !hasCalendar);
      if (hasCalendar && window.FWCharts.renderCalendarChart) {
        window.FWCharts.renderCalendarChart("chart-calendar", calendar, { metric: state.metric });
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

  function bindEvents() {
    elStart.addEventListener("change", () => {
      state.startDate = elStart.value;
      scheduleRefresh();
    });
    elEnd.addEventListener("change", () => {
      state.endDate = elEnd.value;
      scheduleRefresh();
    });
    elBranch.addEventListener("change", () => {
      state.branchId = elBranch.value;
      scheduleRefresh();
    });
    elCategory.addEventListener("change", () => {
      state.categoryId = elCategory.value;
      scheduleRefresh();
    });
    elWindow.addEventListener("change", () => {
      state.window = elWindow.value;
      scheduleRefresh();
    });

    document.querySelectorAll('input[name="metric"]').forEach((radio) => {
      radio.addEventListener("change", (e) => {
        if (e.target.checked) {
          state.metric = e.target.value;
          scheduleRefresh();
        }
      });
    });

    document.querySelectorAll('input[name="granularity"]').forEach((radio) => {
      radio.addEventListener("change", (e) => {
        if (e.target.checked) {
          state.granularity = e.target.value;
          scheduleRefresh();
        }
      });
    });

    elMovingAvg.addEventListener("change", () => {
      state.showMovingAvg = elMovingAvg.checked;
      // Re-render trend chart immediately without extra network request when cached
      if (trendCache && trendCache.data && trendCache.data.some((d) => d.value > 0) && window.FWCharts.renderTrendChart) {
        window.FWCharts.renderTrendChart("chart-trend", trendCache, {
          showMovingAvg: state.showMovingAvg,
          metric: state.metric,
        });
      }
    });

    elReset.addEventListener("click", () => {
      Object.assign(state, DEFAULTS);
      elStart.value = state.startDate;
      elEnd.value = state.endDate;
      elBranch.value = "";
      elCategory.value = "";
      elWindow.value = state.window;
      elMovingAvg.checked = state.showMovingAvg;
      document.querySelector('input[name="metric"][value="quantity"]').checked = true;
      document.querySelector('input[name="granularity"][value="day"]').checked = true;
      scheduleRefresh();
    });
  }

  async function init() {
    bindEvents();
    try {
      filterMeta = await fetchJson("/api/filters");
      if (elRefreshBadge) {
        elRefreshBadge.textContent = `Last refresh: ${filterMeta.last_refresh}`;
      }

      filterMeta.branches.forEach((b) => {
        const opt = document.createElement("option");
        opt.value = b.branch_id;
        opt.textContent = `${b.branch_name} (${b.country})`;
        elBranch.appendChild(opt);
      });

      filterMeta.categories.forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c.category_id;
        opt.textContent = c.category_name;
        elCategory.appendChild(opt);
      });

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

  document.addEventListener("DOMContentLoaded", init);
})();
