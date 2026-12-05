window.FWCharts = window.FWCharts || {};

window.FWCharts.renderTrendChart = function (containerId, payload, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";
  const unitLabel = isCost ? "USD" : "kg";
  const gran = payload.granularity === "week" ? "week" : "day";
  const maWindow = gran === "week" ? 4 : 7;
  const maLabel = gran === "week" ? "4-Week Moving Avg" : "7-Day Moving Avg";

  const raw = payload.data || [];
  const chartData = raw.map((item, idx) => {
    const startIdx = Math.max(0, idx - maWindow + 1);
    let sum = 0;
    for (let j = startIdx; j <= idx; j++) {
      sum += raw[j].value;
    }
    const maVal = Number((sum / (idx - startIdx + 1)).toFixed(2));
    return {
      date: new Date(item.date + "T00:00:00").getTime(),
      dateStr: item.date,
      value: item.value,
      movingAvg: maVal,
    };
  });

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

  const xAxis = chart.xAxes.push(
    am5xy.DateAxis.new(root, {
      baseInterval: { timeUnit: gran, count: 1 },
      renderer: am5xy.AxisRendererX.new(root, { minGridDistance: 55 }),
      tooltip: am5.Tooltip.new(root, {}),
    })
  );

  const yAxis = chart.yAxes.push(
    am5xy.ValueAxis.new(root, {
      min: 0,
      renderer: am5xy.AxisRendererY.new(root, {}),
    })
  );
  yAxis.children.unshift(
    am5.Label.new(root, {
      text: isCost ? "Waste Cost (USD)" : "Waste Quantity (kg)",
      rotation: -90,
      y: am5.p50,
      centerX: am5.p50,
      fontSize: 12,
      fill: am5.color(colors.slate),
    })
  );

  const valueSeries = chart.series.push(
    am5xy.LineSeries.new(root, {
      name: `Waste (${unitLabel})`,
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
  valueSeries.bullets.push(() =>
    am5.Bullet.new(root, {
      sprite: am5.Circle.new(root, {
        radius: gran === "week" ? 4 : 2.5,
        fill: am5.color(colors.coral),
      }),
    })
  );
  valueSeries.data.setAll(chartData);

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
