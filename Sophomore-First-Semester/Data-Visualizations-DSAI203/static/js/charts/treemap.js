window.FWCharts = window.FWCharts || {};

window.FWCharts.renderTreemapChart = function (containerId, payload, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";
  const unitLabel = isCost ? "USD" : "kg";

  const categoryColors = {
    "Bakery": colors.coral,
    "Fruits and Vegetables": colors.amber,
    "Meat and Seafood": "#C74B36",
    "Dairy": colors.teal,
    "Packaged and Frozen": colors.slate,
    "Beverages": colors.turquoise,
  };

  const coloredChildren = (payload.children || []).map((cat) => ({
    name: cat.name,
    nodeSettings: {
      fill: am5.color(categoryColors[cat.name] || colors.forest),
    },
    children: (cat.children || []).map((prod) => ({
      name: prod.name,
      value: prod.value,
      nodeSettings: {
        fill: am5.color(categoryColors[cat.name] || colors.forest),
      },
    })),
  }));

  const root = window.FWCreateRoot("treemap", containerId, "Waste by Category and Product");

  const container = root.container.children.push(
    am5.Container.new(root, {
      width: am5.percent(100),
      height: am5.percent(100),
      layout: root.verticalLayout,
    })
  );

  const series = container.children.push(
    am5hierarchy.Treemap.new(root, {
      singleBranchOnly: true,
      downDepth: 1,
      upDepth: 0,
      initialDepth: 1,
      topDepth: 1,
      valueField: "value",
      categoryField: "name",
      childDataField: "children",
      nodePaddingOuter: 2,
      nodePaddingInner: 2,
    })
  );

  function resolveNodeColor(dataItem) {
    let cur = dataItem;
    while (cur) {
      const name = cur.get("category");
      if (name && categoryColors[name]) {
        return am5.color(categoryColors[name]);
      }
      cur = cur.get("parent");
    }
    return am5.color(colors.forest);
  }

  series.rectangles.template.setAll({
    stroke: am5.color("#FFFFFF"),
    strokeWidth: 1.5,
    tooltipText: isCost
      ? "{category}: ${value.formatNumber('#,##0.00')}"
      : "{category}: {value.formatNumber('#,##0.0')} kg",
  });

  series.rectangles.template.adapters.add("fill", (fill, target) => {
    return target.dataItem ? resolveNodeColor(target.dataItem) : fill;
  });

  series.labels.template.setAll({
    fontSize: 12,
    fill: am5.color("#FFFFFF"),
    text: "{category}\n{value.formatNumber('#,##0.0')} " + unitLabel,
    oversizedBehavior: "truncate",
    textAlign: "center",
  });

  series.labels.template.adapters.add("visible", (visible, target) => {
    const di = target.dataItem;
    const rect = di && di.get("rectangle");
    if (rect && (rect.height() < 34 || rect.width() < 48)) {
      return false;
    }
    return visible;
  });

  const breadcrumbs = container.children.unshift(
    am5hierarchy.BreadcrumbBar.new(root, {
      series: series,
    })
  );
  breadcrumbs.labels.template.setAll({
    fontSize: 12,
    fill: am5.color(colors.forest),
  });

  series.data.setAll([
    {
      name: "All Categories",
      children: coloredChildren,
    },
  ]);
  series.set("selectedDataItem", series.dataItems[0]);

  series.appear(400, 50);
};
