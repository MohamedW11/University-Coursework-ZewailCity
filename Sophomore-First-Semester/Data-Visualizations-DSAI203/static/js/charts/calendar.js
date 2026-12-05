window.FWCharts = window.FWCharts || {};

window.FWCharts.renderCalendarChart = function (containerId, rows, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";
  const unitLabel = isCost ? "USD" : "kg";

  const root = window.FWCreateRoot("calendar", containerId, "Daily Waste Pattern");

  const chart = root.container.children.push(
    am5xy.XYChart.new(root, {
      panX: false,
      panY: false,
      wheelX: "none",
      wheelY: "none",
      layout: root.verticalLayout,
      paddingLeft: 0,
    })
  );

  const weekOrder = [];
  const weekSeen = new Set();
  const weekLabelMap = {};
  rows.forEach((r) => {
    if (!weekSeen.has(r.week)) {
      weekSeen.add(r.week);
      weekOrder.push({ week: r.week, week_label: r.week_label });
      weekLabelMap[r.week] = r.week_label;
    }
  });

  const weekdays = [
    { weekday: "Mon" },
    { weekday: "Tue" },
    { weekday: "Wed" },
    { weekday: "Thu" },
    { weekday: "Fri" },
    { weekday: "Sat" },
    { weekday: "Sun" },
  ];

  const xRenderer = am5xy.AxisRendererX.new(root, {
    minGridDistance: 35,
    opposite: true,
  });
  xRenderer.grid.template.set("visible", false);
  xRenderer.labels.template.setAll({ fontSize: 11 });

  const xAxis = chart.xAxes.push(
    am5xy.CategoryAxis.new(root, {
      categoryField: "week",
      renderer: xRenderer,
    })
  );
  xAxis.get("renderer").labels.template.adapters.add("text", (text, target) => {
    const dc = target.dataItem && target.dataItem.dataContext;
    return dc && dc.week_label ? dc.week_label : text;
  });
  xAxis.data.setAll(weekOrder);

  const yRenderer = am5xy.AxisRendererY.new(root, {
    minGridDistance: 18,
    inversed: true,
  });
  yRenderer.grid.template.set("visible", false);
  yRenderer.labels.template.setAll({ fontSize: 11 });

  const yAxis = chart.yAxes.push(
    am5xy.CategoryAxis.new(root, {
      categoryField: "weekday",
      renderer: yRenderer,
    })
  );
  yAxis.data.setAll(weekdays);


  const series = chart.series.push(
    am5xy.ColumnSeries.new(root, {
      calculateAggregates: true,
      clustered: false,
      xAxis: xAxis,
      yAxis: yAxis,
      categoryXField: "week",
      categoryYField: "weekday",
      valueField: "value",
    })
  );

  series.columns.template.setAll({
    width: am5.percent(92),
    height: am5.percent(86),
    cornerRadiusTL: 4,
    cornerRadiusTR: 4,
    cornerRadiusBL: 4,
    cornerRadiusBR: 4,
    stroke: am5.color("#FFFFFF"),
    strokeWidth: 1.5,
    tooltipText: isCost
      ? "{date} ({weekday}): ${value.formatNumber('#,##0.00')}"
      : "{date} ({weekday}): {value.formatNumber('#,##0.0')} " + unitLabel,
  });

  const minColor = am5.color("#FDECE6");
  const maxColor = am5.color(colors.coral);
  series.set("heatRules", [
    {
      target: series.columns.template,
      min: minColor,
      max: maxColor,
      dataField: "value",
      key: "fill",
    },
  ]);

  series.columns.template.adapters.add("fill", (fill, target) => {
    const di = target.dataItem;
    if (di && di.get("value") === 0) {
      return am5.color("#EFECE3");
    }
    return fill;
  });

  series.data.setAll(rows);

  const heatLegend = chart.children.push(
    am5.HeatLegend.new(root, {
      orientation: "horizontal",
      startColor: minColor,
      endColor: maxColor,
      startText: "Lower waste",
      endText: "Higher waste",
      stepCount: 5,
      width: am5.percent(65),
      centerX: am5.p50,
      x: am5.p50,
      marginTop: 10,
    })
  );
  heatLegend.startLabel.setAll({ fontSize: 11, fill: am5.color(colors.slate) });
  heatLegend.endLabel.setAll({ fontSize: 11, fill: am5.color(colors.slate) });

  series.events.on("datavalidated", () => {
    const vals = rows.map((r) => r.value);
    heatLegend.set("startValue", Math.min(...vals, 0));
    heatLegend.set("endValue", Math.max(...vals, 1));
  });

  chart.appear(400, 50);
};
