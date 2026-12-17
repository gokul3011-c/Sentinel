---
name: data-visualization
description: "Use when building fraud risk charts, a heatmap, a Plotly timeline or a NetworkX relationship graph."
---

# Risk charts, network graphs and heatmaps

Choose a visual encoding that lets an analyst check the underlying numbers.

## Quick reference

1. Define grain, units, time window, timezone, scale and data source. Use lines for ordered time, bars for categories and links for recorded relationships.
2. For a heatmap, fix the legend across comparisons. Give missing observations a distinct pattern. Include a text summary and accessible table with the same filtered data.
3. Verify bin edges, totals and tooltip precision on a synthetic fixture. Recheck at narrow width and with color removed.

## Example

An hour with zero alerts across 20 transactions has a 0% alert rate. An hour with no transactions has no measurable rate.

## Common mistake

Force-directed distance can imply a relationship. Label edges with the observed link and time, and provide an equivalent list.
