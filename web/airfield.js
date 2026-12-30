/* Hand-drawn, top-down airport. Coordinates match the world's two-road metric. */
export const gates = ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"];
const X = [263, 461, 659, 857],
  Y = { A: 194, B: 366 };
const palette = ["#2062b6", "#d04a30", "#147971", "#ad627c", "#6253b5"];
export const bagColors = [
  "#3262d1",
  "#de8238",
  "#207e7a",
  "#934593",
  "#7259c4",
];
export const at = (node) =>
  node === "HUB" ? [84, 280] : [X[Number(node[1]) - 1], Y[node[0]]];

function geometry(a, b) {
  const [x, y] = at(a),
    [u, v] = at(b);
  if (a === b) return [[x, y]];
  if (b === "HUB") return geometry("HUB", a).reverse();
  if (a === "HUB")
    return [
      [x, y],
      [153, y],
      [153, v],
      [u, v],
    ];
  if (y === v || x === u)
    return [
      [x, y],
      [u, v],
    ];
  return [
    [x, y],
    [x, v],
    [u, v],
  ];
}
function smooth(points) {
  let d = `M${points[0].join(" ")}`;
  for (let i = 1; i < points.length - 1; i++) {
    const [x, y] = points[i],
      [a, b] = points[i - 1],
      [c, e] = points[i + 1];
    d += ` L${x + Math.sign(a - x) * 17} ${y + Math.sign(b - y) * 17} Q${x} ${y} ${x + Math.sign(c - x) * 17} ${y + Math.sign(e - y) * 17}`;
  }
  return d + ` L${points.at(-1).join(" ")}`;
}
const route = (a, b) => smooth(geometry(a, b));
const range = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
const use = (name, x, y, angle = 0, scale = 1) =>
  `<use href="#${name}" transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})"/>`;

const defs = `
<defs>
  <pattern id="concrete" width="55" height="55" patternUnits="userSpaceOnUse">
    <rect width="55" height="55" fill="#dce2e7"/>
    <path d="M55 0H0V55" fill="none" stroke="#bbc6ce" stroke-width="1.25"/>
    <path d="M53 54H54V53" stroke="#fff" fill="none"/>
  </pattern>
  <pattern id="roof" width="13" height="13" patternUnits="userSpaceOnUse"><rect width="13" height="13" fill="#edf1f4"/><path d="M2 0V13" stroke="#d4dee4" stroke-width="2"/></pattern>
  <pattern id="hatch" width="7" height="7" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
    <rect width="3.3" height="7" fill="#fcfcff"/>
  </pattern>
  <pattern id="grate" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="3" height="3" fill="#a8bdcc"/><path d="M0 0H3" stroke="#5a7284" stroke-width="1.5"/></pattern>
  <pattern id="grass" width="24" height="7" patternUnits="userSpaceOnUse"><rect width="24" height="7" fill="#abcbb0"/><rect width="12" height="7" fill="#a5c6a9"/></pattern>
  <linearGradient id="fuselage"><stop stop-color="#adbcc9"/><stop offset=".2" stop-color="#eef5fb"/><stop offset=".57" stop-color="white"/><stop offset=".84" stop-color="#f4f7f9"/><stop offset="1" stop-color="#a5b6c5"/></linearGradient>
  <linearGradient id="wing" x2="0" y2="1"><stop stop-color="#eaf0f4"/><stop offset=".5" stop-color="#f9fcff"/><stop offset="1" stop-color="#bdcbd7"/></linearGradient>
  <linearGradient id="building" x2="0" y2="1"><stop stop-color="#f3f7f9"/><stop offset="1" stop-color="#d1dce4"/></linearGradient>
  <filter id="under" x="-35%" y="-40%" width="180%" height="200%"><feDropShadow dx="2.6" dy="5" stdDeviation="2" flood-color="#243c52" flood-opacity=".22"/></filter>
  <filter id="lift" x="-50%" y="-50%" width="200%" height="220%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#18324b" flood-opacity=".25"/></filter>
  <g id="wing-half">
    <path d="M22 49L26 49 27 65 23 65Z" fill="#8fa6b6"/>
    <rect x="20" y="37" width="10" height="22" rx="4" fill="currentColor" stroke="#67859b" stroke-width=".65"/>
    <path d="M20 40h10m-8 15h6" stroke="white" stroke-width="2"/>
    <path d="M22 39h6" stroke="#506279" stroke-width="1.8"/>
    <path d="m8 42 49 32 4 -3 -1 7 -48 -10 -5 -3Z" fill="url(#wing)" stroke="#98aabe" stroke-width=".85" stroke-linejoin="round"/>
    <path d="m11 55 39 18m-34-8 41 11m-23-9-1 4m11 0-1 2m-22-9-1 4" fill="none" stroke="#aabac8" stroke-width=".8"/>
    <path d="M54 72l6 3 .6-4.8L57 74Z" fill="currentColor"/>
    <path d="m8 96 15 14v3L4 109Z" fill="url(#wing)" stroke="#9caebf" stroke-width=".8"/>
  </g>
  <g id="jet">
    <use href="#wing-half"/><use href="#wing-half" transform="scale(-1 1)"/>
    <path d="M0 0Q10 4 10 20V77Q10 89 3 111L0 115-3 111Q-10 89-10 77V20Q-10 4 0 0Z" fill="url(#fuselage)" stroke="#93a8ba" stroke-width=".8"/>
    <path d="m-6 13 4-3h4l4 3-1 1-4-1h-2l-4 1Z" fill="#395269"/>
    <path d="M-8 23V78M8 23V78" stroke="#8299ab" stroke-width="1.2" stroke-dasharray="1.3 3"/>
    <path d="M-7.7 17h15M-7.7 83h15" stroke="#c9d5df"/>
    <path d="m-8 87 16-5L4 108 0 113-4 109Z" fill="currentColor"/>
    <path d="M-6 95 6 88 5 92-5 99Z" fill="#fff" opacity=".85"/>
    <path d="M0 86 4 111 1 117H-2Z" fill="currentColor" stroke="#556a84" stroke-width=".7"/>
    <path d="M1 89 2 111" stroke="#fff" opacity=".6"/>
  </g>
  <g id="van">
    <rect x="-14" y="-7" width="28" height="14" rx="2" fill="#344c60"/>
    <rect x="-14" y="-6" width="18" height="12" rx="1.5" fill="#fff"/>
    <path d="M4-5H12L14-3V3L12 5H4Z" fill="#f9fcff"/>
    <path d="M8-5H11L12 5H8Z" fill="#53687b"/>
    <rect x="3" y="-3" width="3" height="6" rx=".7" fill="#ffb62d"/>
    <path d="M-12-3H1M-12 3H1" stroke="#d0d8e2"/>
  </g>
  <g id="dolly"><rect x="-9" y="-6" width="18" height="12" rx="1.5" fill="#677f91"/><path d="M-7 0H7" stroke="#eff4f9" stroke-width="9"/><path d="M-6 0H6" stroke="#bdc9d3" stroke-width="6"/><path d="M0-4V4" stroke="#94a7b9"/></g>
  <g id="cartTrain"><path d="M-36 0H12" stroke="#586a79" stroke-width="2.5"/>${range(3, (i) => use("dolly", 9 - 21 * i, 0))}</g>
  <g id="fan"><rect x="-9" y="-9" width="18" height="18" rx="2" fill="#c1ccd6" stroke="#a9b9c6"/><circle r="6.8" fill="url(#grate)"/><path d="M-5-5L5 5M5-5L-5 5" stroke="#d3dee5" stroke-width="1.7"/></g>
  <g id="cone"><path d="M-4 3 0-4 4 3Z" stroke="#d66236" fill="#fff" stroke-width="1.7"/></g>
  <g id="arrow"><path d="M-7 0H6m-5-5 6 5-6 5" stroke="#fff" stroke-width="2.5" stroke-linejoin="round" fill="none" opacity=".87"/></g>
  <g id="dock"><rect width="21" height="11" x="-10.5" y="-5.5" rx="1" fill="#c8d6de" stroke="#afbdca"/><path d="M-8-3H8M-8 0H8M-8 3H8" stroke="#8fa6b7" stroke-width=".9"/></g>
  <g id="bay">
    <path d="M-86 23V103Q-86 116-75 122L-59 131H59L78 122Q86 117 86 104V23" fill="none" stroke="#fafcfd" stroke-width="2.6"/>
    <path d="M-82 23V103Q-82 114-72 119L-59 127H59L74 119Q82 115 82 103V23" fill="none" stroke="#c77e71" stroke-width="1.1"/>
    <path d="M0 27V131M-10 31H10M-10 36H10M-8 41H8" stroke="#dba34a" fill="none" stroke-width="2"/>
    <rect x="-79" y="29" width="27" height="65" fill="url(#hatch)" opacity=".82"/>
    <path d="M-44 13V38L-11 45" fill="none" stroke="#8498a8" stroke-width="16" opacity=".5" transform="translate(3 4)"/>
    <path d="M-44 13V38L-11 45" fill="none" stroke="#859bac" stroke-width="14"/>
    <path d="M-44 13V38L-11 45" fill="none" stroke="#edf2f4" stroke-width="11"/>
    <path d="M-44 13V38L-11 45" fill="none" stroke="#ced9e2" stroke-dasharray="1.5 4" stroke-width="10"/>
    <circle cx="-44" cy="38" r="8" fill="#f4f7fa" stroke="#9badbc"/>
    <path d="M44 43H77V80H44Z" fill="#d0d9e1" stroke="#f8fbff" stroke-width="1.8"/>
    <path d="M60 43V80" stroke="#f8fbff" stroke-width="1.8"/>
    ${use("cone", 37, 116)}${use("cone", -36, 116)}
  </g>
  <g id="concourse">
    <path d="M0 0H1010V23H0Z" fill="#748da3"/>
    <path d="M0 0H1010V17H0Z" fill="url(#roof)"/>
    <path d="M0 20H1010" stroke="#b6c9d8" stroke-width="2" stroke-dasharray="9 2"/>
    ${range(9, (i) => use("dock", 65 + i * 110, 6))}
  </g>
</defs>`;

function baseMap() {
  const bays = gates
    .map((g, i) => {
      const x = X[i % 4],
        flip = i > 3;
      return `<g transform="translate(${x} ${flip ? 560 : 0}) rotate(${flip ? 180 : 0})">
        <use href="#bay"/>
        ${i % 3 !== 0 ? use("van", 52, 59, 90, 0.76) : use("cartTrain", 60, 61, 90, 0.6)}
        ${i % 3 === 2 ? use("van", -54, 97, 28, 0.7) : ""}
        ${i % 3 === 0 ? use("dolly", 69, 63, 90, 0.8) : ""}
        ${i % 4 === 1 ? use("van", 67, 58, -90, 0.8) : ""}
    </g>`;
    })
    .join("");
  const green = X.slice(0, 3)
    .map(
      (x, i) => `
    <g transform="translate(${x + 30} 225)">
      <rect width="138" height="110" rx="20" fill="#8eb096" stroke="#fff" stroke-width="1.3"/>
      <rect x="3" y="3" width="132" height="104" rx="18" fill="url(#grass)"/>
      <rect x="8" y="8" width="122" height="94" rx="14" stroke="#b7d1b7" fill="none"/>
      <path d="M11 ${i === 1 ? 68 : 30}H127" stroke="#96b79f" stroke-width="2" stroke-dasharray="3 5"/>
      <rect x="${i % 2 ? 12 : 105}" y="${i % 2 ? 14 : 78}" width="19" height="13" rx="1" fill="#d3dfcf" stroke="#76978a"/>
      <path d="M${i % 2 ? 16 : 109} ${i % 2 ? 19 : 83}h10" stroke="#859e98" stroke-width="4"/>
    </g>`,
    )
    .join("");
  const track = `M84 280H153M153 194V366M153 194H1000M153 366H1000${X.map((x) => `M${x} 194V366`).join("")}`;
  return `<rect width="1000" height="560" fill="url(#concrete)"/>
      <path d="M0 144H1000M0 416H1000" stroke="#f2f5f8" stroke-width="2.8"/>
      ${bays}${use("concourse", 0, 0)}${use("concourse", 1000, 560, 180)}
      <g stroke-linejoin="round" fill="none" stroke-linecap="round">
        <path d="${track}" stroke="#9aa9b5" stroke-width="43"/>
        <path d="${track}" stroke="#f8f9fa" stroke-width="39"/>
        <path d="${track}" stroke="#a4b1bd" stroke-width="34"/>
        <path d="M162 194H1000M162 366H1000${X.map((x) => `M${x} 196V364`).join("")}" stroke="#f5f7fa" stroke-width="1.8" stroke-dasharray="9 8"/>
        <path d="M975 0V560" stroke="#7a8c9b" stroke-width="54"/>
        <path d="M951 0V560M998 0V560" stroke="#fff" stroke-width="1.5"/>
        <path d="M975 0V560" stroke="#ffd25a" stroke-width="2"/>
        <path d="M975 0V25Q975 125 875 125M975 560V535Q975 435 875 435" stroke="#edc060" stroke-width="2"/>
      </g>
      ${green}
      ${range(4, (i) => use("arrow", 204 + i * 198, 204))}
      ${range(4, (i) => use("arrow", 204 + i * 198, 355, 180))}
      ${use("van", 904, 185, 180)}${use("cartTrain", 895, 376, 180, 0.7)}
      <g opacity=".95" stroke="#f9fbfc" stroke-width="2" fill="none">
      <path d="M176 222H239V336H176Z"/>${range(5, (i) => `<path d="M176 ${240 + i * 19}h63"/>`)}
      <path d="M882 222H936V336H882Z"/>${range(5, (i) => `<path d="M882 ${240 + i * 19}h54"/>`)}
      </g>
      ${use("cartTrain", 218, 231, 0, 0.84)}${use("van", 204, 249)}${use("van", 207, 306, 180, 0.9)}${use("cartTrain", 194, 325, 180, 0.86)}
      ${use("van", 907, 268)}${use("van", 907, 286)}${use("cartTrain", 916, 306, 0, 0.74)}
      <g fill="#edf4f7" stroke="#fff" stroke-width="2">
        <path d="M0 67H96V124H0Z M0 439H96V496H0Z" fill="none"/>
        ${range(3, (i) => `<path d="M0 ${81 + i * 14}H96M0 ${453 + i * 14}H96"/>`)}
      </g>
      ${use("cartTrain", 51, 75, 0, 0.78)}${use("cartTrain", 45, 103, 0, 0.8)}
      ${use("van", 66, 474, 0, 0.8)}${use("van", 34, 460, 0, 0.8)}
      <g filter="url(#under)">
        <rect x="-14" y="139" width="97" height="282" rx="8" fill="#98aebb"/>
        <rect x="-14" y="139" width="92" height="282" rx="6" fill="url(#roof)"/>
        <rect x="6" y="151" width="60" height="258" fill="url(#building)" stroke="#c1ced7"/>
        <rect x="1" y="238" width="77" height="85" fill="#8faaba"/>
        <rect x="1" y="241" width="72" height="79" fill="#c2d1dc"/>
        ${range(3, (i) => use("fan", 34, 171 + i * 23))}${range(3, (i) => use("fan", 34, 344 + i * 23))}
        ${range(3, (i) => use("dock", 86, 160 + i * 22, 90))}${range(3, (i) => use("dock", 86, 354 + i * 22, 90))}
      </g>
      <path d="M96 158V224M96 336V402" stroke="#fff" stroke-width="5" stroke-dasharray="4 2"/>
      <g font-size="12" font-weight="750" fill="#40516b" letter-spacing="1.5">
        <text x="14" y="50">NORTH</text><text x="14" y="522">SOUTH</text>
      </g>`;
}

export function setupMap(svg) {
  svg.innerHTML =
    defs +
    baseMap() +
    `<g id="aircraft"></g><g id="paths"></g><g id="flags"></g><g id="tug"></g>`;
}

function flag(g, b, focus, delivery, old) {
  const [x, y] = at(g),
    north = g[0] === "A",
    yy = y + (north ? -42 : 42);
  const muted = !b && !old,
    bg = delivery ? "#116a57" : old ? "#ad4939" : focus ? "#1549d0" : "#162d45";
  const width = muted ? 54 : old ? 103 : 123;
  return `<g transform="translate(${x} ${yy})" class="gate-sign ${muted ? "vacant" : ""}" data-gate="${g}" filter="url(#lift)">
     <g class="flag-scale">
     <path d="M-6 ${north ? 14 : -14}l6 ${north ? 7 : -7} 6 ${north ? -7 : 7}" fill="${muted ? "#eff4fa" : bg}"/>
     <rect x="${-width / 2}" y="-16" width="${width}" height="32" rx="6" fill="${muted ? "#f6f9fb" : bg}" stroke="${focus ? "white" : "none"}" stroke-width="2"/>
     ${
       muted
         ? `<text x="0" y="6" text-anchor="middle" font-size="18" font-weight="800" fill="#68798a">${g}</text>`
         : `
     <rect x="${-width / 2 + 3}" y="-13" width="39" height="26" rx="3.9" fill="${delivery ? "#bcead8" : old ? "#ffdbd1" : "#ffcf49"}"/>
     <text x="${-width / 2 + 22.5}" y="6.5" font-size="19" font-weight="850" text-anchor="middle" fill="#102438">${g}</text>
     <text x="21" y="6" font-size="${old ? 15 : 17.5}" font-weight="750" text-anchor="middle" fill="white">${old ? "Old" : b.flight}</text>`
     }
     </g>
  </g>`;
}

function tugShape(cargo) {
  return `<g filter="url(#lift)">
    <path d="M-13 0H-66" stroke="#22384b" stroke-width="3" />
    ${range(
      2,
      (i) => `<g transform="translate(${-29 - 26 * i} 0)">
      <rect x="-8" y="-10" width="16" height="20" rx="3" fill="#263d56"/>
      <rect x="-11" y="-8.5" width="22" height="17" rx="2" fill="#fff" stroke="#425d72" stroke-width="1.4"/>
      <rect x="-8" y="-6" width="16" height="12" rx="2" fill="${cargo[i] || "#a8bdcf"}"/>
      <path d="M-4-5V5M4-5V5" stroke="white" stroke-width="1.8" opacity=".78"/>
    </g>`,
    )}
    <path d="M-7-10H7m-14 20H7" stroke="#19364a" stroke-width="7" stroke-dasharray="3 7" stroke-linecap="round"/>
    <rect x="-15" y="-11" width="30" height="22" rx="4" fill="#ffcb36" stroke="#202e42" stroke-width="1.6"/>
    <rect x="-5" y="-9" width="13" height="18" rx="2" fill="#203a51"/>
    <path d="M-4-7H4V7H-4Z" fill="#fff"/><path d="M-13-8V8M-10-8V8" stroke="#ae6c16" stroke-width="1.2"/>
    <path d="M13-7V-3M13 7V3" stroke="#fff" stroke-width="3"/>
    <rect x="-2" y="-4" width="4" height="8" rx="1.6" fill="#fb9824"/>
  </g>`;
}
let animation,
  lastDirection = 0,
  lastAir = "";
export function drawMap(svg, state, previous, ms, highlight) {
  const q = (sel) => svg.querySelector(sel),
    bags = state.bags;
  const focus =
    highlight ||
    state.next?.to ||
    bags.find((b) => b.id === state.next?.bag)?.gate ||
    state.route[0];
  const flights = gates.map((g) => bags.find((b) => b.gate === g));
  const active = state.changes.at(-1);
  let air = "",
    flags = "";
  gates.forEach((gate, i) => {
    const b = flights[i],
      old =
        !b &&
        active?.from === gate &&
        bags.some(
          (o) => o.flight === active.flight && o.status !== "delivered",
        );
    const [x] = at(gate);
    if (b) {
      const idx = bags.indexOf(b);
      air += `<g transform="translate(${x} ${i < 4 ? 31 : 529}) rotate(${i < 4 ? 0 : 180})" color="${palette[idx]}" filter="url(#under)">
          ${use("jet", 0, 0, 0, idx % 2 === 0 ? 0.94 : 0.88)}</g>`;
    }
    flags += flag(gate, b, focus === gate, b?.status === "delivered", old);
  });
  if (air !== lastAir || !q("#aircraft").childElementCount) {
    q("#aircraft").innerHTML = air;
    lastAir = air;
  }
  const heading = state.location === "HUB";
  flags += `<g filter="url(#lift)" transform="translate(84 233)">
    <g class="flag-scale">
    <rect x="-35" y="-15" width="70" height="30" rx="6" fill="#192e47"/>
    <text fill="white" text-anchor="middle" y="6" font-size="17" font-weight="850" letter-spacing=".7">HUB</text>
    </g>
  </g>`;
  q("#flags").innerHTML = flags;

  const driving = previous && previous.location !== state.location && ms > 0;
  const [tx, ty] = at(state.location);
  const nextNode =
    highlight ||
    state.next?.to ||
    (heading && state.next?.op === "scan" ? state.route[0] || focus : null);
  const forward =
    nextNode && nextNode !== state.location
      ? route(state.location, nextNode)
      : "";
  const past = driving ? route(previous.location, state.location) : "";
  q("#paths").innerHTML = `
    ${past ? `<path id="travel-path" d="${past}" stroke="#315ec9" stroke-width="7" fill="none" opacity=".58"/>` : ""}
    ${
      forward
        ? `<g id="forecast" stroke-linecap="round" fill="none">
      <path d="${forward}" stroke="#fff" stroke-opacity=".95" stroke-width="9.5"/>
      <path d="${forward}" stroke="#2756e7" stroke-width="5.4" stroke-dasharray="9 8"/>
      <circle cx="${at(nextNode)[0]}" cy="${at(nextNode)[1]}" r="7" fill="#2756e7" stroke="white" stroke-width="3"/>
    </g>`
        : ""
    }`;
  const tug = q("#tug");
  const cargo = bags
    .filter((b) => b.status === "loaded")
    .map((b) => bagColors[bags.indexOf(b)]);
  tug.innerHTML = `<circle r="23" fill="#1c54de" opacity=".16"/><circle r="20" fill="#fff" stroke="#244ee0" stroke-width="2.6"/><g id="train">${tugShape(cargo)}</g>`;
  const train = q("#train");
  if (animation) cancelAnimationFrame(animation);
  const pose = (x, y, a) => {
    tug.setAttribute("transform", `translate(${x} ${y})`);
    train.setAttribute("transform", `rotate(${a})`);
    lastDirection = a;
  };
  if (!driving) {
    pose(tx, ty, heading || !previous ? 0 : lastDirection);
    return;
  }
  const path = q("#travel-path"),
    forecast = q("#forecast"),
    length = path.getTotalLength(),
    start = performance.now();
  if (forecast) forecast.style.opacity = 0;
  const frame = (now) => {
    const t = Math.min(1, Math.max(0, (now - start) / ms));
    const step = t * t * (3 - 2 * t) * length;
    const p = path.getPointAtLength(Math.max(0, step - 1)),
      r = path.getPointAtLength(Math.min(length, step + 1));
    pose(
      (p.x + r.x) / 2,
      (p.y + r.y) / 2,
      (Math.atan2(r.y - p.y, r.x - p.x) * 180) / Math.PI,
    );
    if (t < 1) {
      animation = requestAnimationFrame(frame);
    } else {
      path.remove();
      pose(tx, ty, heading ? 0 : lastDirection);
      if (forecast) forecast.style.opacity = 1;
    }
  };
  frame(start);
}
