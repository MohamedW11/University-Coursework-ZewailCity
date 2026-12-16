// PDF and CSV export handlers for the dashboard

const EXPORT_CHART_ORDER = [
  { key: "trend", title: "1. Waste Over Time" },
  { key: "sankey", title: "2. Where Does the Food Go? (kg)" },
  { key: "map", title: "3. Branch Waste Hotspots" },
  { key: "calendar", title: "4. Daily Waste Pattern" },
  { key: "treemap", title: "5. Waste by Category and Product" },
  { key: "bubble", title: "6. Expiry Risk: Stock vs. Sales Speed" },
];

function formatExportNum(val, decimals) {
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

async function waitUntilDashboardReady(timeoutMs) {
  if (timeoutMs === undefined) {
    timeoutMs = 10000;
  }
  const start = Date.now();
  while (window.FWDashboardState && window.FWDashboardState.isLoading) {
    if (Date.now() - start > timeoutMs) {
      break;
    }
    await new Promise(function (resolve) {
      setTimeout(resolve, 100);
    });
  }
}

async function handleExportPdf() {
  const btn = document.getElementById("export-pdf-btn");
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Preparing...";

  try {
    await waitUntilDashboardReady(10000);

    const dash = window.FWDashboardState;
    const state = dash.state;
    const summary = dash.latestSummary || {};
    const allNearRows = dash.latestNearExpiry || [];
    const nearRows = allNearRows.slice(0, 20);
    const registry = window.FWExportRegistry || {};

    // Export each chart as a PNG image
    const chartImages = {};
    let exportingInstance = null;

    for (let i = 0; i < EXPORT_CHART_ORDER.length; i++) {
      const item = EXPORT_CHART_ORDER[i];
      const entry = registry[item.key];
      if (entry && entry.exporting) {
        if (!exportingInstance) {
          exportingInstance = entry.exporting;
        }
        try {
          chartImages[item.key] = await entry.exporting.export("png");
        } catch (err) {
          console.warn("Could not export chart " + item.key + ":", err);
          chartImages[item.key] = null;
        }
      } else {
        chartImages[item.key] = null;
      }
    }

    // Create a temporary amCharts root if no charts had data
    let tempRoot = null;
    if (!exportingInstance) {
      const tempDiv = document.createElement("div");
      tempDiv.style.display = "none";
      document.body.appendChild(tempDiv);
      tempRoot = am5.Root.new(tempDiv);
      exportingInstance = am5plugins_exporting.Exporting.new(tempRoot, {});
    }

    const pdfmake = await exportingInstance.getPdfmake();
    if (tempRoot) {
      tempRoot.dispose();
    }

    const asOfDate = summary.as_of_date || "2026-11-30";
    const filename = "FoodWaste_Report_" + state.startDate + "_" + state.endDate + ".pdf";

    let wasteRateText = "N/A";
    if (summary.waste_rate !== null && summary.waste_rate !== undefined) {
      wasteRateText = formatExportNum(summary.waste_rate, 2) + "%";
    }

    // Build KPI table for page 1
    const kpiBody = [
      [
        { text: "Metric", style: "tableHeader" },
        { text: "Value", style: "tableHeader" },
        { text: "Scope / Notes", style: "tableHeader" },
      ],
      ["Total Food Waste", formatExportNum(summary.waste_kg, 1) + " kg", "Selected date range, branch, and category"],
      ["Waste Cost", "$" + formatExportNum(summary.waste_cost, 2), "Waste quantity x batch unit cost (USD)"],
      ["Waste Rate", wasteRateText, "Wasted / (Sold + Completed Donations + Wasted) x 100"],
      ["Donated Food", formatExportNum(summary.donated_kg, 1) + " kg", "Completed charity donations only"],
      [
        "Near-Expiry Stock",
        formatExportNum(summary.near_expiry_kg, 1) + " kg",
        "On-hand stock expiring within <= " + state.window + " days as of " + asOfDate,
      ],
    ];

    // Build Top 20 Batches to Review table for page 5
    const reviewBody = [
      [
        { text: "Risk", style: "tableHeader" },
        { text: "Branch", style: "tableHeader" },
        { text: "Product", style: "tableHeader" },
        { text: "Batch", style: "tableHeader" },
        { text: "On Hand (kg)", style: "tableHeader" },
        { text: "Expiry", style: "tableHeader" },
        { text: "Days", style: "tableHeader" },
        { text: "Avg Sales", style: "tableHeader" },
        { text: "Suggested Action", style: "tableHeader" },
      ],
    ];

    if (nearRows.length === 0) {
      reviewBody.push([
        { text: "No batches within the selected expiry window.", colSpan: 9, italics: true, color: "#6B7280" },
        {}, {}, {}, {}, {}, {}, {}, {},
      ]);
    } else {
      for (let i = 0; i < nearRows.length; i++) {
        const r = nearRows[i];
        let riskColor = "#6B7280";
        if (r.risk === "High") {
          riskColor = "#14532D";
        } else if (r.risk === "Medium") {
          riskColor = "#4B5563";
        }

        reviewBody.push([
          { text: r.risk, bold: true, color: riskColor },
          r.branch_name,
          r.product_name,
          "#" + r.batch_id,
          { text: formatExportNum(r.on_hand, 2), alignment: "right" },
          r.expiry_date,
          { text: String(r.days_to_expiry), alignment: "right" },
          { text: formatExportNum(r.avg_daily_sales, 2), alignment: "right" },
          r.action,
        ]);
      }
    }

    const content = [
      {
        text: "Food Waste Report - " + state.startDate + " to " + state.endDate,
        style: "title",
        margin: [0, 0, 0, 14],
      },
      {
        table: {
          headerRows: 1,
          widths: [140, 110, "*"],
          body: kpiBody,
        },
        layout: "lightHorizontalLines",
      },
    ];

    // Add 2 charts per page
    for (let i = 0; i < EXPORT_CHART_ORDER.length; i = i + 2) {
      const first = EXPORT_CHART_ORDER[i];
      const second = EXPORT_CHART_ORDER[i + 1];

      content.push({ text: first.title, style: "sectionHeader", pageBreak: "before", margin: [0, 0, 0, 4] });
      if (chartImages[first.key]) {
        content.push({ image: chartImages[first.key], fit: [770, 225], alignment: "center", margin: [0, 0, 0, 12] });
      } else {
        content.push({ text: "No data for these filters.", italics: true, color: "#6B7280", margin: [0, 10, 0, 20] });
      }

      if (second) {
        content.push({ text: second.title, style: "sectionHeader", margin: [0, 4, 0, 4] });
        if (chartImages[second.key]) {
          content.push({ image: chartImages[second.key], fit: [770, 225], alignment: "center" });
        } else {
          content.push({ text: "No data for these filters.", italics: true, color: "#6B7280", margin: [0, 10, 0, 10] });
        }
      }
    }

    content.push({
      text: "Batches to Review (Top " + nearRows.length + " within <= " + state.window + " days as of " + asOfDate + ")",
      style: "sectionHeader",
      pageBreak: "before",
      margin: [0, 0, 0, 6],
    });
    content.push({
      table: {
        headerRows: 1,
        widths: [46, 95, 95, 42, 62, 64, 34, 52, "*"],
        body: reviewBody,
      },
      layout: "lightHorizontalLines",
      fontSize: 8.5,
    });
    content.push({
      text: "Prompts for staff review, not food-safety approval. Simulated data.",
      fontSize: 8.5,
      italics: true,
      color: "#6B7280",
      margin: [0, 8, 0, 0],
    });

    const docDefinition = {
      pageSize: "A4",
      pageOrientation: "landscape",
      pageMargins: [28, 26, 28, 26],
      content: content,
      styles: {
        title: { fontSize: 18, bold: true, color: "#14532D" },
        sectionHeader: { fontSize: 12, bold: true, color: "#14532D" },
        tableHeader: { bold: true, fontSize: 8.5, color: "#14532D", fillColor: "#F9FAFB" },
      },
      defaultStyle: {
        fontSize: 9.5,
        color: "#111827",
      },
    };

    await pdfmake.createPdf(docDefinition).download(filename);
  } catch (err) {
    console.error("PDF export failed:", err);
    const errBanner = document.getElementById("api-error-banner");
    if (errBanner) {
      errBanner.textContent = "PDF export failed: " + (err.message || err);
      errBanner.hidden = false;
    }
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
}

function handleExportCsv() {
  const dash = window.FWDashboardState;
  const qs = dash.buildQueryString(false);
  window.location.href = "/api/near-expiry.csv?" + qs;
}

function initExportButtons() {
  const pdfBtn = document.getElementById("export-pdf-btn");
  const csvBtn = document.getElementById("export-csv-btn");
  if (pdfBtn) {
    pdfBtn.addEventListener("click", handleExportPdf);
  }
  if (csvBtn) {
    csvBtn.addEventListener("click", handleExportCsv);
  }
}

document.addEventListener("DOMContentLoaded", initExportButtons);
