const shapes = {
  simulator: '<path d="M3 4h18v13H3zM8 21h8m-4-4v4M6 10h3l2-3 3 7 2-4h2"/>',
  compare: '<path d="M4 20V9h4v11zm6 0V4h4v16zm6 0v-7h4v7z"/>',
  trace: '<path d="M3 13h4l3-9 4 16 3-9h4"/>',
  help: '<circle cx="12" cy="12" r="9.2"/><path d="M9.4 9.2a2.7 2.7 0 1 1 4.4 2.1C12.3 12.5 12 12.8 12 14m0 3h.01"/>',
  github:
    '<path stroke="none" fill="currentColor" d="M12 1.8A10.3 10.3 0 0 0 8.74 21.9c.52.1.7-.22.7-.5v-2c-2.88.63-3.49-1.23-3.49-1.23-.47-1.19-1.15-1.51-1.15-1.51-.94-.64.07-.63.07-.63 1.04.07 1.58 1.06 1.58 1.06.93 1.59 2.43 1.13 3.02.86.09-.67.36-1.13.66-1.39-2.3-.26-4.7-1.15-4.7-5.1 0-1.13.4-2.05 1.06-2.77-.1-.26-.46-1.31.1-2.73 0 0 .87-.28 2.84 1.06a9.9 9.9 0 0 1 5.17 0c1.98-1.34 2.84-1.06 2.84-1.06.56 1.42.21 2.47.1 2.73.67.72 1.06 1.64 1.06 2.77 0 3.97-2.42 4.83-4.73 5.09.38.32.7.95.7 1.92v2.93c0 .28.18.6.7.5A10.3 10.3 0 0 0 12 1.8Z"/>',
  arrowUpRight: '<path d="M6 18 18 6M6 6h12v12"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  left: '<path d="m15 6-6 6 6 6"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  rotate: '<path d="M3 10a9 9 0 1 1 1.3 7M3 4v6h6"/>',
  shuffle:
    '<path d="M3 6h3c5 0 7 12 12 12h3m-4-4 4 4-4 4M3 18h3c1.7 0 3.1-1.6 4.2-3.4M14 9c1.1-1.6 2.5-3 4-3h3m-4-4 4 4-4 4"/>',
  play: '<path d="M6 4.5a1 1 0 0 1 1.5-.87l13 7.5a1 1 0 0 1 0 1.74l-13 7.5a1 1 0 0 1-1.5-.87Z" stroke="none" fill="currentColor"/>',
  pause: '<path d="M6 5h4v14H6zm8 0h4v14h-4Z" fill="currentColor"/>',
  step: '<path d="M5 5v14l10-7zM19 5v14"/>',
  forward: '<path d="M3 5v14l9-7zM12 5v14l9-7Z"/>',
  swap: '<path d="M4 7h16l-4-4m4 14H4l4 4"/>',
  check: '<path d="m5 12 4 4L19 6" stroke-width="2.6"/>',
  cross: '<path d="M6 6l12 12M6 18 18 6"/>',
  alert:
    '<path d="M11 4 2 19q-.5 1 1 1h18q1.5 0 1-1L13 4q-1-2-2 0Z"/><path d="M12 9v4m0 3h.01"/>',
  bag: '<rect x="4" y="7" width="16" height="13" rx="3"/><path d="M9 7V4q0-1 1-1h4q1 0 1 1v3m-7 4v5m8-5v5M8 20v1m8-1v1"/>',
  plane:
    '<path d="m3 14 7-3V5c0-4 4-4 4 0v6l7 3v2l-7-1v4l2 1v1l-4-1-4 1v-1l2-1v-4l-7 1z"/>',
  bot: '<rect x="3" y="7" width="18" height="13" rx="4"/><path d="M12 3v4M9 3h3m-4 9v3m8-3v3"/>',
  layers: '<path d="m3 7 9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',
  upload: '<path d="M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5"/>',
  receipt: '<path d="M5 3v18l3-2 4 2 4-2 3 2V3l-3 2-4-2-4 2zM9 10h6m-6 4h4"/>',
  expand: '<path d="M4 9V4h5m6 0h5v5m0 6v5h-5M4 15v5h5"/>',
  radio:
    '<circle cx="12" cy="12" r="2"/><path d="M8 7a7 7 0 0 0 0 10M16 7a7 7 0 0 1 0 10M5 4a11 11 0 0 0 0 16M19 4a11 11 0 0 1 0 16"/>',
  fork: '<path d="M6 19v-4c0-4 12-2 12-8V4M6 4v15m8-12 4-4 4 4M2 7l4-4 4 4"/>',
  link: '<path d="M9 15l6-6m-5-2 3-3a5 5 0 0 1 7 7l-3 3m-3 3-3 3a5 5 0 0 1-7-7l3-3"/>',
  flag: '<path d="M5 21V4c5-3 9 3 14 0v10c-5 3-9-3-14 0"/>',
  list: '<path d="M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1"/>',
  chart: '<path d="M4 20V4m0 16h17M7 15l5-6 3 4 6-9"/>',
  scan: '<path d="M4 9V4h5m6 0h5v5m0 6v5h-5M4 15v5h5M3 12h18"/>',
  tag: '<path d="M3 4h9l10 10-8 8L3 11z"/><circle cx="8" cy="8" r="1.4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9h.01"/>',
};
export const icon = (key, n = 18) =>
  `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${shapes[key] || ""}</svg>`;
export const hydrate = () =>
  document.querySelectorAll("[data-i]").forEach((el) => {
    el.innerHTML = icon(el.dataset.i, +(el.dataset.size || 18));
  });
