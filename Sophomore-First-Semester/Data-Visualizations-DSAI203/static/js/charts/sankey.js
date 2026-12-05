window.FWCharts = window.FWCharts || {};

window.FWCharts.renderSankeyChart = function (containerId, payload) {
  const colors = window.FWColors;
  const links = payload.links || [];

  const nodeColorMap = {
    "Opening stock": colors.slate,
    "Received": colors.forest,
    "Available": colors.forest,
    "Sold": colors.teal,
    "Donated": colors.turquoise,
    "Wasted": colors.coral,
    "Still in stock": colors.amber,
  };

  const root = window.FWCreateRoot("sankey", containerId, "Where Does the Food Go?");

  const series = root.container.children.push(
    am5flow.Sankey.new(root, {
      sourceIdField: "from",
      targetIdField: "to",
      valueField: "value",
      paddingRight: 115,
      paddingLeft: 10,
      paddingTop: 12,
      paddingBottom: 12,
      nodeWidth: 16,
      nodePadding: 18,
    })
  );

  const seenNodes = new Set();
  const nodeData = [];
  links.forEach((lnk) => {
    [lnk.from, lnk.to].forEach((nodeId) => {
      if (!seenNodes.has(nodeId)) {
        seenNodes.add(nodeId);
        nodeData.push({
          id: nodeId,
          fill: am5.color(nodeColorMap[nodeId] || colors.slate),
        });
      }
    });
  });

  series.nodes.rectangles.template.setAll({
    fillOpacity: 0.95,
    strokeOpacity: 0,
  });

  series.nodes.labels.template.setAll({
    fontSize: 12,
    fontWeight: "600",
    fill: am5.color("#1E272C"),
  });

  series.links.template.setAll({
    fillStyle: "gradient",
    fillOpacity: 0.45,
    tooltipText: "{sourceId} \u2192 {targetId}: {value.formatNumber('#,##0.0')} kg",
  });

  series.nodes.data.setAll(nodeData);
  series.data.setAll(links);

  series.appear(400, 50);
};
