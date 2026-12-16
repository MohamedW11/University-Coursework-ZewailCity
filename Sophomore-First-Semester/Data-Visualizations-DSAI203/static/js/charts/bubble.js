// Chart 4: Expiry Risk: Stock vs. Sales Speed (bubble chart)
window.FWCharts = window.FWCharts || {};

function sortBySalesAsc(a, b) {
  return a.avg_daily_sales - b.avg_daily_sales;
}

window.FWCharts.renderBubbleChart = function (containerId, rows) {
  const colors = window.FWColors;
  const root = window.FWCreateRoot("bubble", containerId, "Expiry Risk: Stock vs. Sales Speed");

  const chart = root.container.children.push(
    am5xy.XYChart.new(root, {
      panX: false,
      panY: false,
      wheelX: "none",
      wheelY: "none",
      layout: root.verticalLayout,
    })
  );

  // X Axis: average daily sales
  const xAxis = chart.xAxes.push(
    am5xy.ValueAxis.new(root, {
      min: 0,
      extraMax: 0.08,
      renderer: am5xy.AxisRendererX.new(root, { minGridDistance: 60 }),
      tooltip: am5.Tooltip.new(root, {}),
    })
  );
  xAxis.children.push(
    am5.Label.new(root, {
      text: "Avg Daily Sales (kg/day, last 14 days)",
      x: am5.p50,
      centerX: am5.p50,
      fontSize: 12,
      fill: am5.color(colors.slate),
    })
  );

  // Y Axis: days left until expiry
  const yAxis = chart.yAxes.push(
    am5xy.ValueAxis.new(root, {
      min: 0,
      max: 30,
      strictMinMax: true,
      renderer: am5xy.AxisRendererY.new(root, { minGridDistance: 40 }),
      tooltip: am5.Tooltip.new(root, {}),
    })
  );
  yAxis.children.unshift(
    am5.Label.new(root, {
      text: "Days to Expiry",
      rotation: -90,
      y: am5.p50,
      centerX: am5.p50,
      fontSize: 12,
      fill: am5.color(colors.slate),
    })
  );

  // Find min and max stock on hand to scale bubble radius
  let minOnHand = rows[0].on_hand;
  let maxOnHand = rows[0].on_hand;
  for (let i = 1; i < rows.length; i++) {
    if (rows[i].on_hand < minOnHand) {
      minOnHand = rows[i].on_hand;
    }
    if (rows[i].on_hand > maxOnHand) {
      maxOnHand = rows[i].on_hand;
    }
  }

  let heatMax = maxOnHand;
  if (maxOnHand === minOnHand) {
    heatMax = minOnHand + 1;
  }

  const riskConfigs = [
    { level: "High", label: "High Risk", color: colors.coral },
    { level: "Medium", label: "Medium Risk", color: colors.amber },
    { level: "Low", label: "Low Risk", color: colors.teal },
  ];

  // Create one series per risk level
  for (let i = 0; i < riskConfigs.length; i++) {
    const cfg = riskConfigs[i];
    const subset = [];
    for (let j = 0; j < rows.length; j++) {
      if (rows[j].risk === cfg.level) {
        subset.push(rows[j]);
      }
    }
    subset.sort(sortBySalesAsc);

    const series = chart.series.push(
      am5xy.LineSeries.new(root, {
        name: cfg.label,
        xAxis: xAxis,
        yAxis: yAxis,
        valueXField: "avg_daily_sales",
        valueYField: "days_to_expiry",
        valueField: "on_hand",
        fill: am5.color(cfg.color),
        stroke: am5.color(cfg.color),
        calculateAggregates: true,
      })
    );

    series.strokes.template.set("visible", false);

    const circleTemplate = am5.Template.new({});
    circleTemplate.setAll({
      fill: am5.color(cfg.color),
      fillOpacity: 0.72,
      stroke: am5.color("#FFFFFF"),
      strokeWidth: 1,
      tooltipText:
        "[bold]{product_name}[/] (#{batch_id})\n" +
        "Branch: {branch_name}\n" +
        "Risk: {risk} ({action})\n" +
        "On Hand: {on_hand.formatNumber('#,##0.0')} kg\n" +
        "Avg Sales: {avg_daily_sales.formatNumber('#,##0.0')} kg/day\n" +
        "Days to Expiry: {days_to_expiry}",
    });

    series.set("heatRules", [
      {
        target: circleTemplate,
        min: 6,
        max: 26,
        minValue: minOnHand,
        maxValue: heatMax,
        dataField: "value",
        key: "radius",
      },
    ]);

    series.bullets.push(function () {
      return am5.Bullet.new(root, {
        sprite: am5.Circle.new(root, {}, circleTemplate),
      });
    });

    series.data.setAll(subset);
  }

  chart.set("cursor", am5xy.XYCursor.new(root, { behavior: "none", xAxis: xAxis, yAxis: yAxis }));

  const legend = chart.children.push(
    am5.Legend.new(root, {
      centerX: am5.p50,
      x: am5.p50,
      marginTop: 8,
    })
  );
  legend.data.setAll(chart.series.values);

  chart.appear(400, 50);
};
