// Chart 2: Waste by Category and Product (hierarchical treemap with drill-down)
window.FWCharts = window.FWCharts || {};

window.FWCharts.renderTreemapChart = function (containerId, payload, options) {
  const colors = window.FWColors;
  const isCost = options.metric === "cost";

  let unitLabel = "kg";
  if (isCost) {
    unitLabel = "USD";
  }

  const categoryColors = {
    "Bakery": colors.coral,
    "Fruits and Vegetables": colors.amber,
    "Meat and Seafood": "#C74B36",
    "Dairy": colors.teal,
    "Packaged and Frozen": colors.slate,
    "Beverages": colors.turquoise,
  };

  // Apply category colors to each category and its child products
  const rawCategories = payload.children || [];
  const coloredChildren = [];

  for (let i = 0; i < rawCategories.length; i++) {
    const cat = rawCategories[i];
    const catColor = categoryColors[cat.name] || colors.forest;
    const rawProds = cat.children || [];
    const prodList = [];

    for (let j = 0; j < rawProds.length; j++) {
      const prod = rawProds[j];
      prodList.push({
        name: prod.name,
        value: prod.value,
        nodeSettings: {
          fill: am5.color(catColor),
        },
      });
    }

    coloredChildren.push({
      name: cat.name,
      nodeSettings: {
        fill: am5.color(catColor),
      },
      children: prodList,
    });
  }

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

  // Look up category color from the node or its parent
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

  let tooltipStr = "{category}: {value.formatNumber('#,##0.0')} kg";
  if (isCost) {
    tooltipStr = "{category}: ${value.formatNumber('#,##0.00')}";
  }

  series.rectangles.template.setAll({
    stroke: am5.color("#FFFFFF"),
    strokeWidth: 1.5,
    tooltipText: tooltipStr,
  });

  series.rectangles.template.adapters.add("fill", function (fill, target) {
    if (target.dataItem) {
      return resolveNodeColor(target.dataItem);
    }
    return fill;
  });

  series.labels.template.setAll({
    fontSize: 12,
    fill: am5.color("#FFFFFF"),
    text: "{category}\n{value.formatNumber('#,##0.0')} " + unitLabel,
    oversizedBehavior: "truncate",
    textAlign: "center",
  });

  // Hide labels inside tiny tiles so text does not overflow
  series.labels.template.adapters.add("visible", function (visible, target) {
    const di = target.dataItem;
    const rect = di && di.get("rectangle");
    if (rect && (rect.height() < 34 || rect.width() < 48)) {
      return false;
    }
    return visible;
  });

  // Breadcrumb bar to navigate back after clicking into a category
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
