export type Observation = {
  parameters: Record<string, number>;
  trial: number;
  netReturn: string;
  resultId: string;
};

export function axisRange(values: number[], floor = -Infinity): [number, number] {
  const minimum = Math.min(...values);
  const maximum = Math.max(...values);
  if (minimum < maximum) return [minimum, maximum];
  const padding = Math.max(0.01, Math.abs(minimum) * 0.05);
  return [Math.max(floor, minimum - padding), maximum + padding];
}

export function controlsFor(point: Observation, xAxis: string, yAxis: string) {
  return Object.fromEntries(Object.entries(point.parameters)
    .filter(([key]) => key !== xAxis && key !== yAxis)
    .sort(([first], [second]) => first.localeCompare(second)));
}

export function heatmapFor(points: Observation[], xAxis: string, yAxis: string, controls: Record<string, number>) {
  const columns = [...new Set(points.map(point => point.parameters[xAxis]))].sort((first, second) => first - second);
  const levels = [...new Set(points.map(point => point.parameters[yAxis]))].sort((first, second) => second - first);
  const expected = Object.entries(controls);
  const matches = points.filter(point => {
    const fixed = controlsFor(point, xAxis, yAxis);
    return Object.keys(fixed).length === expected.length && expected.every(([key, value]) => fixed[key] === value);
  });
  const cells = new Map(matches.map(point => [`${point.parameters[xAxis]}:${point.parameters[yAxis]}`, point]));
  return {
    columns, rows: levels.map(level => ({
      level, cells: columns.map(column => cells.get(`${column}:${level}`)),
    })),
  };
}
