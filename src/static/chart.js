const pick = document.querySelector("#series");
const chart = document.querySelector("#chart");
const status = document.querySelector("#chart-status");
const jsonLink = document.querySelector("#chart-json");
let currentRequest;

function svg(name, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

async function draw() {
  currentRequest?.abort();
  const request = new AbortController();
  currentRequest = request;
  const url = "/chart-data/" + pick.value + ".json";
  chart.setAttribute("hidden", "");
  jsonLink.hidden = true;
  status.textContent = "Loading chart…";
  try {
    const response = await fetch(url, {signal: request.signal, credentials: "omit"});
    if (!response.ok) throw new Error("HTTP " + response.status);
    const { series, points } = await response.json();
    if (request.signal.aborted) return;

    // One linear scale per series, with a midpoint for constant values.
    const values = points.map(([, value]) => value);
    const lo = values.reduce((a, b) => Math.min(a, b));
    const hi = values.reduce((a, b) => Math.max(a, b));
    const dates = points.map(([day]) => Date.parse(day));
    const first = dates[0];
    const last = dates.at(-1);
    const x = time => first === last ? 335 : 58 + (time - first) / (last - first) * 554;
    const y = value => hi === lo ? 130 : 222 - (value - lo) / (hi - lo) * 184;
    const label = new Intl.NumberFormat(undefined, {maximumSignificantDigits: 5});
    const content = [svg("title", {}, series + " monthly observations")];
    for (const tick of hi === lo ? [lo] : [lo, (lo + hi) / 2, hi]) {
      content.push(svg("line", {x1: 58, x2: 612, y1: y(tick), y2: y(tick), stroke: "#9ca3af"}));
      content.push(svg("text", {x: 50, y: y(tick) + 4, "text-anchor": "end",
        fill: "currentColor", "font-size": 11}, label.format(tick)));
    }
    content.push(svg("polyline", {
      points: points.map(([, value], i) => x(dates[i]) + "," + y(value)).join(" "),
      fill: "none", stroke: "#287bb5", "stroke-width": 2,
    }));
    points.forEach(([day, value], i) => {
      const dot = svg("circle", {cx: x(dates[i]), cy: y(value), r: 4, fill: "#287bb5"});
      dot.append(svg("title", {}, day + ": " + label.format(value)));
      content.push(dot);
    });
    for (const i of points.length === 1 ? [0] : [0, points.length - 1]) {
      content.push(svg("text", {x: x(dates[i]), y: 249, "text-anchor": i === 0 ? "start" : "end",
        fill: "currentColor", "font-size": 11}, points[i][0]));
    }
    chart.replaceChildren(...content);
    chart.removeAttribute("hidden");
    jsonLink.href = url;
    jsonLink.hidden = false;
    status.textContent = series + " · " + points.length + " observations";
  } catch (error) {
    if (error.name !== "AbortError") status.textContent = "Could not load the chart: " + error.message;
  }
}

pick.addEventListener("change", draw);
draw();
