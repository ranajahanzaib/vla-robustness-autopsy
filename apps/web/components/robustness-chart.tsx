"use client";

import dynamic from "next/dynamic";
import type { EChartsOption } from "echarts";
import type { RobustnessMetric } from "@/lib/api";

const Chart = dynamic(() => import("echarts-for-react"), { ssr: false });

export function RobustnessChart({ metrics }: { metrics: RobustnessMetric[] }) {
  const families = [...new Set(metrics.map((item) => item.perturbation))];
  const severities = [...new Set(metrics.map((item) => item.severity))];
  const option: EChartsOption = {
    animation: false,
    color: ["#54d7e4", "#a78bfa", "#f5b85b"],
    grid: { left: 42, right: 20, top: 38, bottom: 48 },
    legend: { top: 2, right: 8, textStyle: { color: "#94a3b8", fontSize: 11 } },
    tooltip: {
      trigger: "axis",
      backgroundColor: "#101821",
      borderColor: "#293442",
      textStyle: { color: "#e6edf3", fontSize: 12 },
      valueFormatter: (value) => typeof value === "number" ? `${(value * 100).toFixed(1)}%` : "Not evaluated",
    },
    xAxis: {
      type: "category",
      data: families,
      axisLabel: { color: "#94a3b8", fontSize: 10, interval: 0, rotate: 0 },
      axisLine: { lineStyle: { color: "#293442" } },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 1,
      axisLabel: { color: "#718096", formatter: (value: number) => `${Math.round(value * 100)}%` },
      splitLine: { lineStyle: { color: "#202a35", type: "dashed" } },
    },
    series: severities.map((severity) => ({
      name: severity,
      type: "line",
      smooth: false,
      showSymbol: true,
      symbolSize: 7,
      connectNulls: false,
      lineStyle: { width: 2 },
      data: families.map((family) => {
        const metric = metrics.find((item) => item.perturbation === family && item.severity === severity);
        return metric?.perturbed?.rate ?? null;
      }),
    })),
  };

  if (!metrics.length) {
    return (
      <div className="chart-empty" role="status">
        <span className="chart-empty-mark">—</span>
        <strong>No perturbation outcomes</strong>
        <span>Dimensions remain unevaluated until matched policy rollouts are ingested.</span>
      </div>
    );
  }

  return <Chart option={option} style={{ height: 300, width: "100%" }} notMerge lazyUpdate aria-label="Success rate by perturbation family and severity" />;
}
