window.FWCharts = window.FWCharts || {};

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

  const values = rows.map((r) => r.on_hand);
  const minOnHand = Math.min(...values);
  const maxOnHand = Math.max(...values);

  const riskConfigs = [
    { level: "High", label: "High Risk", color: colors.coral },
    { level: "Medium", label: "Medium Risk", color: colors.amber },
    { level: "Low", label: "Low Risk", color: colors.teal },
  ];

  riskConfigs.forEach((cfg) => {
    const subset = rows
      .filter((r) => r.risk === cfg.level)
      .slice()
      .sort((a, b) => a.avg_daily_sales - b.avg_daily_sales);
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
        maxValue: maxOnHand === minOnHand ? minOnHand + 1 : maxOnHand,
        dataField: "value",
        key: "radius",
      },
    ]);

    series.bullets.push(() =>
      am5.Bullet.new(root, {
        sprite: am5.Circle.new(root, {}, circleTemplate),
      })
    );

    series.data.setAll(subset);
  });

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
