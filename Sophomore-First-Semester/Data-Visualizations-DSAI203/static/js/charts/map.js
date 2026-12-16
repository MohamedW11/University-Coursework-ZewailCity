// Chart 5: Branch Waste Hotspots (interactive map)
window.FWCharts = window.FWCharts || {};

window.FWCharts.renderMapChart = function (containerId, rows, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";
  const selectedId = options.selectedBranchId;

  const root = window.FWCreateRoot("map", containerId, "Branch Waste Hotspots");

  const chart = root.container.children.push(
    am5map.MapChart.new(root, {
      panX: "translateX",
      panY: "translateY",
      wheelY: "zoom",
      projection: am5map.geoMercator(),
      homeGeoPoint: { longitude: 43.2, latitude: 26.2 },
      homeZoomLevel: 4.6,
    })
  );

  // World country shapes
  const polygonSeries = chart.series.push(
    am5map.MapPolygonSeries.new(root, {
      geoJSON: am5geodata_worldLow,
      exclude: ["AQ"],
    })
  );
  polygonSeries.mapPolygons.template.setAll({
    fill: am5.color("#E8E4DA"),
    stroke: am5.color("#FFFFFF"),
    strokeWidth: 0.8,
  });

  // Center map on Egypt and the Gulf
  polygonSeries.events.on("datavalidated", function () {
    chart.goHome(0);
  });

  // Find maximum metric value to scale marker sizes
  let maxMetric = 1;
  for (let i = 0; i < rows.length; i++) {
    let val = rows[i].waste_kg;
    if (isCost) {
      val = rows[i].waste_cost;
    }
    if (val > maxMetric) {
      maxMetric = val;
    }
  }

  // Build point markers for each branch
  const pointData = [];
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    let metricVal = r.waste_kg;
    if (isCost) {
      metricVal = r.waste_cost;
    }

    const rate = r.waste_rate;
    let tierColor = colors.slate;
    if (rate !== null && rate !== undefined) {
      if (rate < 5.0) {
        tierColor = colors.teal;
      } else if (rate <= 10.0) {
        tierColor = colors.amber;
      } else {
        tierColor = colors.coral;
      }
    }

    const isSelected = selectedId !== null && r.branch_id === selectedId;
    const radius = 8 + Math.round((metricVal / maxMetric) * 14);

    let metricDisplay = "";
    if (isCost) {
      metricDisplay = "$" + metricVal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    } else {
      metricDisplay = metricVal.toLocaleString(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " kg";
    }

    let rateStr = "N/A";
    if (rate !== null) {
      rateStr = rate.toFixed(2) + "%";
    }

    let strokeColor = "#FFFFFF";
    let strokeWidth = 1.5;
    if (isSelected) {
      strokeColor = colors.forest;
      strokeWidth = 4;
    }

    let fillOpacity = 0.92;
    if (selectedId !== null && !isSelected) {
      fillOpacity = 0.55;
    }

    pointData.push({
      geometry: { type: "Point", coordinates: [r.longitude, r.latitude] },
      branch_id: r.branch_id,
      branch_name: r.branch_name,
      city: r.city,
      country: r.country,
      waste_kg: r.waste_kg,
      waste_cost: r.waste_cost,
      waste_rate_str: rateStr,
      donated_kg: r.donated_kg,
      near_expiry_kg: r.near_expiry_kg,
      metric_display: metricDisplay,
      radius: radius,
      fillColor: tierColor,
      strokeColor: strokeColor,
      strokeWidth: strokeWidth,
      fillOpacity: fillOpacity,
    });
  }

  const pointSeries = chart.series.push(am5map.MapPointSeries.new(root, {}));

  pointSeries.bullets.push(function (rootObj, seriesObj, dataItem) {
    const d = dataItem.dataContext;
    const circle = am5.Circle.new(rootObj, {
      radius: d.radius,
      fill: am5.color(d.fillColor),
      fillOpacity: d.fillOpacity,
      stroke: am5.color(d.strokeColor),
      strokeWidth: d.strokeWidth,
      cursorOverStyle: "pointer",
      tooltipText:
        "[bold]{branch_name}[/] ({country})\n" +
        "Waste: {metric_display}\n" +
        "Waste Rate: {waste_rate_str}\n" +
        "Donated: {donated_kg.formatNumber('#,##0.0')} kg\n" +
        "Near-Expiry: {near_expiry_kg.formatNumber('#,##0.0')} kg\n" +
        "[italic]Click to filter by branch[/]",
    });

    circle.events.on("click", function () {
      if (options.onSelectBranch) {
        options.onSelectBranch(d.branch_id);
      }
    });

    return am5.Bullet.new(rootObj, { sprite: circle });
  });

  pointSeries.data.setAll(pointData);

  chart.appear(400, 50);
};
