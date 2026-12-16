// Chart 1: Waste Over Time (line chart with optional moving average)
window.FWCharts = window.FWCharts || {};

window.FWCharts.renderTrendChart = function (containerId, payload, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";

  let unitLabel = "kg";
  if (isCost) {
    unitLabel = "USD";
  }

  let gran = "day";
  let maWindow = 7;
  let maLabel = "7-Day Moving Avg";
  if (payload.granularity === "week") {
    gran = "week";
    maWindow = 4;
    maLabel = "4-Week Moving Avg";
  }

  // Build chart data and compute rolling moving average
  const raw = payload.data || [];
  const chartData = [];
  for (let i = 0; i < raw.length; i++) {
    let startIdx = i - maWindow + 1;
    if (startIdx < 0) {
      startIdx = 0;
    }

    let sum = 0;
    let count = 0;
    for (let j = startIdx; j <= i; j++) {
      sum = sum + raw[j].value;
      count = count + 1;
    }

    const maVal = Number((sum / count).toFixed(2));
    chartData.push({
      date: new Date(raw[i].date + "T00:00:00").getTime(),
      dateStr: raw[i].date,
      value: raw[i].value,
      movingAvg: maVal,
    });
  }

  const root = window.FWCreateRoot("trend", containerId, "Waste Over Time");

  const chart = root.container.children.push(
    am5xy.XYChart.new(root, {
      panX: false,
      panY: false,
      wheelX: "none",
      wheelY: "none",
      layout: root.verticalLayout,
    })
  );

  // Date X-Axis
  const xAxis = chart.xAxes.push(
    am5xy.DateAxis.new(root, {
      baseInterval: { timeUnit: gran, count: 1 },
      renderer: am5xy.AxisRendererX.new(root, { minGridDistance: 55 }),
      tooltip: am5.Tooltip.new(root, {}),
    })
  );

  // Numeric Y-Axis
  let yTitle = "Waste Quantity (kg)";
  if (isCost) {
    yTitle = "Waste Cost (USD)";
  }

  const yAxis = chart.yAxes.push(
    am5xy.ValueAxis.new(root, {
      min: 0,
      renderer: am5xy.AxisRendererY.new(root, {}),
    })
  );
  yAxis.children.unshift(
    am5.Label.new(root, {
      text: yTitle,
      rotation: -90,
      y: am5.p50,
      centerX: am5.p50,
      fontSize: 12,
      fill: am5.color(colors.slate),
    })
  );

  // Main coral waste line
  const valueSeries = chart.series.push(
    am5xy.LineSeries.new(root, {
      name: "Waste (" + unitLabel + ")",
      xAxis: xAxis,
      yAxis: yAxis,
      valueYField: "value",
      valueXField: "date",
      stroke: am5.color(colors.coral),
      fill: am5.color(colors.coral),
      tooltip: am5.Tooltip.new(root, {
        labelText: "{dateStr}: {valueY.formatNumber('#,##0.0')} " + unitLabel,
      }),
    })
  );
  valueSeries.strokes.template.setAll({ strokeWidth: 2.5 });

  let bulletRadius = 2.5;
  if (gran === "week") {
    bulletRadius = 4;
  }

  valueSeries.bullets.push(function () {
    return am5.Bullet.new(root, {
      sprite: am5.Circle.new(root, {
        radius: bulletRadius,
        fill: am5.color(colors.coral),
      }),
    });
  });
  valueSeries.data.setAll(chartData);

  // Optional dashed moving average line
  if (options.showMovingAvg) {
    const maSeries = chart.series.push(
      am5xy.LineSeries.new(root, {
        name: maLabel,
        xAxis: xAxis,
        yAxis: yAxis,
        valueYField: "movingAvg",
        valueXField: "date",
        stroke: am5.color(colors.slate),
        fill: am5.color(colors.slate),
        tooltip: am5.Tooltip.new(root, {
          labelText: maLabel + ": {valueY.formatNumber('#,##0.0')} " + unitLabel,
        }),
      })
    );
    maSeries.strokes.template.setAll({
      strokeWidth: 2,
      strokeDasharray: [5, 4],
    });
    maSeries.data.setAll(chartData);
  }

  chart.set(
    "cursor",
    am5xy.XYCursor.new(root, {
      behavior: "none",
      xAxis: xAxis,
    })
  );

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
