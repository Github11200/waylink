(() => {
  "use strict";

  const LINKEDIN = new URLSearchParams(location.search).get("network") === "linkedin";
  const API = LINKEDIN ? "/api/linkedin" : "/api";
  const profileURL = (name) => LINKEDIN ? `https://www.linkedin.com/in/${encodeURIComponent(name)}/` : `https://www.instagram.com/${encodeURIComponent(name)}/`;
  // ================================================================= utils
  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => (n == null ? "–" : n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e4 ? (n / 1e3).toFixed(1) + "k" : n.toLocaleString());
  const plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
  const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ms = (t) => (reduceMotion() ? 0 : t);
  const cleanName = (s) => {
    s = (s || "").trim();
    const m = s.match(LINKEDIN ? /linkedin\.com\/in\/([^/?#\s]+)/i : /instagram\.com\/([^/?#\s]+)/i);
    const name = (m ? m[1] : s).replace(/^@/, "").replace(/\/+$/, "");
    return LINKEDIN && name.startsWith("ACo") ? name : name.toLowerCase();
  };

  async function api(path, opts = {}) {
    const r = await fetch(path.replace(/^\/api(?=\/|$)/, API), { headers: { "Content-Type": "application/json" }, ...opts });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) {
      const err = new Error(typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? (j.detail[0]?.msg || "Invalid request") : r.statusText);
      err.status = r.status;
      throw err;
    }
    return j;
  }
  const post = (path, body) => api(path, { method: "POST", body: JSON.stringify(body || {}) });

  const ls = (() => { try { return window.localStorage; } catch { return null; } })();
  const load = (k, d) => { try { const v = ls && ls.getItem((LINKEDIN ? "li4:" : "ig3:") + k); return v == null ? d : JSON.parse(v); } catch { return d; } };
  const save = (k, v) => { try { ls && ls.setItem((LINKEDIN ? "li4:" : "ig3:") + k, JSON.stringify(v)); } catch {} };

  const ICON = {
    chev: `<svg class="chev" viewBox="0 0 8 13"><path d="m1.5 1.5 5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    back: `<svg viewBox="0 0 20 20"><path d="M12.5 4.5 7 10l5.5 5.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    route: `<svg viewBox="0 0 20 20"><path d="M5 16.5V9.5a3 3 0 0 1 3-3h7.5m0 0-3-3m3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    expand: `<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="2.6" fill="currentColor"/><g stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M10 2.8v2.4M10 14.8v2.4M2.8 10h2.4M14.8 10h2.4M4.9 4.9l1.7 1.7M13.4 13.4l1.7 1.7M4.9 15.1l1.7-1.7M13.4 6.6l1.7-1.7"/></g></svg>`,
    center: `<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="6" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="10" cy="10" r="2.2" fill="currentColor"/></svg>`,
    ig: `<svg viewBox="0 0 20 20"><rect x="3" y="3" width="14" height="14" rx="4.2" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="10" cy="10" r="3.2" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="14.2" cy="5.8" r="1" fill="currentColor"/></svg>`,
    search: `<svg viewBox="0 0 20 20"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="m13 13 4.5 4.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`,
    noroute: `<svg viewBox="0 0 44 44"><circle cx="10" cy="32" r="5" fill="none" stroke="currentColor" stroke-width="2.4"/><circle cx="34" cy="12" r="5" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M14 28c4-4 4-8 9-9M30 16c-2 2-3 4-5 5" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="2 4"/></svg>`,
    lock: `<svg viewBox="0 0 44 44"><rect x="10" y="19" width="24" height="18" rx="4" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M15 19v-5a7 7 0 0 1 14 0v5" fill="none" stroke="currentColor" stroke-width="2.4"/></svg>`,
  };

  // ================================================================= degrees & colors
  const DEGREES = [
    { key: "0", label: "From", color: "#ff9f0a" },
    { key: "1", label: "1st", color: "#5ac8fa" },
    { key: "2", label: "2nd", color: "#30d158" },
    { key: "3", label: "3rd", color: "#bf5af2" },
    { key: "4", label: "4th", color: "#ff375f" },
    { key: "5", label: "5th+", color: "#ffd60a" },
    { key: "u", label: "Not linked", color: "#8e8e93" },
  ];
  const degKey = (d) => (d == null || d >= 50 ? "u" : d >= 5 ? "5" : String(d));
  const DEG_COLOR = Object.fromEntries(DEGREES.map((x) => [x.key, x.color]));
  const PALETTE = ["#0a84ff", "#ff375f", "#30d158", "#ff9f0a", "#bf5af2", "#5ac8fa", "#ffd60a", "#ac8e68", "#64d2ff", "#ff6961", "#a2845e", "#66d4cf"];
  const AVATAR_COLORS = ["#ff9f0a", "#5ac8fa", "#30d158", "#bf5af2", "#ff375f", "#0a84ff", "#ac8e68", "#64d2ff"];
  const hashColor = (s) => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) | 0; return AVATAR_COLORS[Math.abs(h) % AVATAR_COLORS.length]; };
  const avatar = (pk, username, size = "") =>
    `<span class="avatar ${size}" style="background:${hashColor(username || pk)}">${esc((username || "?")[0].toUpperCase())}${LINKEDIN ? "" : `<img alt="" loading="lazy" src="/api/avatar/${esc(pk)}" onerror="this.remove()">`}</span>`;

  // ================================================================= state
  const view = {
    minDeg: load("minDeg", 3),
    maxNodes: load("maxNodes", 2000),
    colorBy: load("colorBy", "depth"),
    mutualOnly: load("mutualOnly", false),
    showNames: load("showNames", true),
    hiddenDeg: new Set(load("hiddenDeg", [])),
    theme: load("theme", "auto"),
  };

  const S = {
    me: null,               // {username, pk}
    from: null,             // user json of the map's root
    loggedIn: false,
    mode: "any",            // route type
    route: null,            // {loading, result, active, error, deepening}
    routeHi: null,          // {nodes: Map(pk->routeIdx), links: Map(key->routeIdx), ids: []}
    raw: null,
    nodes: new Map(),
    adj: new Map(),
    hover: null,
    selected: null,         // node object or {id,u,...}
    focusId: null,
    hi: new Set(),
    inflight: new Set(),
    cluster: new Map(),
    clusterColor: new Map(),
    version: "",
    fitted: false,
    status: null,
    conns: { pk: null, list: null, filter: "all", q: "", limit: 150, loading: false },
  };

  // ================================================================= theme
  let T = {};
  function readTheme() {
    const cs = getComputedStyle(document.documentElement);
    const v = (n) => cs.getPropertyValue(n).trim();
    T = {
      node: v("--g-node"), label: v("--g-label"), link: v("--g-link"), linkMutual: v("--g-link-mutual"), linkHi: v("--g-link-hi"),
      route: v("--g-route"), routeAlt: v("--g-route-alt"), ring: v("--g-ring"), ringDark: v("--g-ring-dark"), map: v("--map"), red: v("--red"),
    };
  }
  function applyTheme() {
    if (view.theme === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", view.theme);
    readTheme();
    redraw();
  }
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { readTheme(); redraw(); });

  // ================================================================= graph
  const idOf = (x) => (typeof x === "object" ? x.id : x);
  const linkKey = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
  const rootId = () => (S.from ? S.from.pk : null);
  const destId = () => (S.route && S.route.result ? S.route.result.destination.pk : null);
  const onRoute = (id) => S.routeHi && S.routeHi.nodes.has(id);

  const radius = (n) => {
    if (n.id === rootId() || n.id === destId()) return 9;
    if (onRoute(n.id)) return 7;
    return Math.min(13, 2.6 + Math.sqrt(n.deg || 1) * 0.55) + (n.c ? 1.2 : 0);
  };
  const nodeColor = (n) => {
    if (n.id === rootId()) return DEG_COLOR["0"];
    if (view.colorBy === "depth") return DEG_COLOR[degKey(n.d)];
    return S.clusterColor.get(S.cluster.get(n.id)) || T.node;
  };

  const el = $("#graph");
  const Graph = new ForceGraph(el)
    .backgroundColor("rgba(0,0,0,0)")
    .nodeId("id")
    .nodeRelSize(1)
    .nodeVal((n) => radius(n) ** 2)
    .nodeLabel(() => "")
    .nodeCanvasObjectMode(() => "replace")
    .nodeCanvasObject(drawNode)
    .nodePointerAreaPaint((n, color, ctx) => {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(n.x, n.y, radius(n) + 2.5, 0, 2 * Math.PI);
      ctx.fill();
    })
    .linkColor(linkColor)
    .linkWidth(linkWidth)
    .linkCanvasObjectMode((l) => (routeIdxOfLink(l) != null ? "replace" : undefined))
    .linkCanvasObject(drawRouteLink)
    .onNodeHover((n) => { S.hover = n || null; el.style.cursor = n ? "pointer" : ""; updateHighlight(); })
    .onNodeClick((n) => openPerson(n.id))
    .onNodeRightClick((n) => expand(n.id))
    .onBackgroundClick(() => { if (S.selected) closePerson(); })
    .d3AlphaDecay(0.045)
    .d3VelocityDecay(0.4)
    .cooldownTicks(220)
    .onEngineStop(() => {
      if (S.pendingFit) { const f = S.pendingFit; S.pendingFit = null; f(); return; }
      // frame the map, and re-frame when it has grown a lot — unless the user has moved the camera
      const count = Graph.graphData().nodes.length;
      if (!S.routeHi && count && (!S.fitted || (!S.userMoved && count > (S.fittedCount || 0) * 1.3 + 5))) {
        S.fitted = true; S.fittedCount = count; fitTo(() => true);
      }
    });
  el.addEventListener("wheel", () => (S.userMoved = true), { passive: true });
  el.addEventListener("pointerdown", () => (S.userMoved = true));
  Graph.d3Force("charge").strength((n) => (n.c ? -110 : -24)).distanceMax(520).theta(0.95);
  Graph.d3Force("link").distance((l) => (l.m ? 32 : 46));

  function routeIdxOfLink(l) {
    if (!S.routeHi) return null;
    const v = S.routeHi.links.get(linkKey(idOf(l.source), idOf(l.target)));
    return v == null ? null : v;
  }
  function linkColor(l) {
    if (S.hover) {
      const f = S.hover.id, a = idOf(l.source), b = idOf(l.target);
      return a === f || b === f ? T.linkHi : "rgba(0,0,0,0)";
    }
    if (S.routeHi) return "rgba(0,0,0,0)";
    if (S.selected && S.hi.size) {
      const f = S.selected.id, a = idOf(l.source), b = idOf(l.target);
      return a === f || b === f ? T.linkHi : "rgba(0,0,0,0)";
    }
    return l.m ? T.linkMutual : T.link;
  }
  function linkWidth(l) { return S.hover || S.selected ? 1.1 : l.m ? 0.7 : 0.35; }

  // Maps-style route: a casing stroke under a colored line; one-way follows are dashed.
  function drawRouteLink(l, ctx, scale) {
    const idx = routeIdxOfLink(l);
    const active = idx === S.route.active;
    const a = l.source, b = l.target;
    if (a.x == null || b.x == null) return;
    const w = (active ? 6 : 3.5) / Math.max(0.35, Math.min(scale, 2.2));
    ctx.save();
    ctx.lineCap = "round";
    ctx.globalAlpha = S.hover && !(S.hi.has(a.id) && S.hi.has(b.id)) ? 0.25 : 1;
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
    ctx.lineWidth = w + 3 / scale; ctx.strokeStyle = T.map; ctx.stroke();
    if (!l.m) ctx.setLineDash([w * 1.4, w * 1.1]);
    ctx.lineWidth = w; ctx.strokeStyle = active ? T.route : T.routeAlt; ctx.stroke();
    ctx.restore();
  }

  function drawNode(n, ctx, scale) {
    const r = radius(n);
    const routeNode = onRoute(n.id);
    const isRoot = n.id === rootId(), isDest = n.id === destId();
    let dim = false;
    if (S.hover) dim = !S.hi.has(n.id);
    else if (S.routeHi) dim = !routeNode;
    else if (S.selected) dim = !S.hi.has(n.id);
    ctx.globalAlpha = dim ? (S.routeHi && !S.hover ? 0.14 : 0.08) : 1;

    ctx.beginPath();
    ctx.arc(n.x, n.y, r, 0, 2 * Math.PI);
    ctx.fillStyle = isDest ? T.red : nodeColor(n);
    ctx.fill();
    if (routeNode || isRoot || isDest || n === S.selected) {
      ctx.lineWidth = 2.4 / scale;
      ctx.strokeStyle = n === S.selected ? T.ringDark : T.ring;
      ctx.stroke();
    }
    if (S.inflight.has(n.id)) {
      ctx.setLineDash([3 / scale, 3 / scale]);
      ctx.lineWidth = 1.8 / scale;
      ctx.strokeStyle = T.ringDark;
      ctx.beginPath();
      ctx.arc(n.x, n.y, r + 4 / scale + 1, 0, 2 * Math.PI);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    if (!dim && view.showNames) {
      const strong = n === S.hover || n === S.selected || isRoot || isDest || routeNode;
      const show = strong || (S.hover && scale > 1.2) || r * scale > 10 || scale > 5;
      if (show && n.u) {
        const fs = (strong ? 12.5 : 11) / scale;
        ctx.font = `${strong ? 600 : 400} ${fs}px system-ui, -apple-system, "SF Pro Text", sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        const y = n.y + r + 3 / scale;
        if (strong) { ctx.lineWidth = 3 / scale; ctx.strokeStyle = T.map; ctx.lineJoin = "round"; ctx.strokeText(n.u, n.x, y); }
        ctx.fillStyle = T.label;
        ctx.fillText(n.u, n.x, y);
      }
    }
    ctx.globalAlpha = 1;
  }

  function redraw() { Graph.linkWidth(linkWidth); }

  function updateHighlight() {
    S.hi.clear();
    const f = S.hover || S.selected;
    if (f) {
      S.hi.add(f.id);
      for (const id of S.adj.get(f.id) || []) S.hi.add(id);
    }
    redraw();
  }

  function computeClusters(nodes, adj) {
    const label = new Map();
    for (const n of nodes) label.set(n.id, S.cluster.get(n.id) ?? n.id);
    const order = nodes.map((n) => n.id);
    for (let it = 0; it < 12; it++) {
      for (let i = order.length - 1; i > 0; i--) { const j = (Math.random() * (i + 1)) | 0; [order[i], order[j]] = [order[j], order[i]]; }
      let changed = 0;
      for (const id of order) {
        const nb = adj.get(id);
        if (!nb || !nb.size) continue;
        const cnt = new Map();
        let best = label.get(id), bc = 0;
        for (const m of nb) { const L = label.get(m); const c = (cnt.get(L) || 0) + 1; cnt.set(L, c); if (c > bc) { bc = c; best = L; } }
        if (best !== label.get(id)) { label.set(id, best); changed++; }
      }
      if (changed < order.length * 0.005) break;
    }
    const size = new Map();
    for (const L of label.values()) size.set(L, (size.get(L) || 0) + 1);
    const big = [...size.entries()].filter(([, s]) => s >= 4).sort((a, b) => b[1] - a[1]).slice(0, PALETTE.length);
    const colors = new Map(), used = new Set();
    for (const [L] of big) { const c = S.clusterColor.get(L); if (c && !used.has(c)) { colors.set(L, c); used.add(c); } }
    for (const [L] of big) { if (colors.has(L)) continue; const c = PALETTE.find((p) => !used.has(p)); if (c) { colors.set(L, c); used.add(c); } }
    S.cluster = label;
    S.clusterColor = colors;
  }

  function rebuild() {
    const data = S.raw;
    if (!data) return;
    const keep = new Map();
    for (const n of data.nodes) {
      const ex = S.nodes.get(n.id);
      keep.set(n.id, ex ? Object.assign(ex, n) : { ...n });
    }
    const visible = (n) => !view.hiddenDeg.has(degKey(n.d)) || n.id === rootId() || onRoute(n.id) || (S.selected && n.id === S.selected.id);
    let links = data.links.filter((l) => {
      const a = keep.get(l.source), b = keep.get(l.target);
      return a && b && visible(a) && visible(b);
    });
    if (view.mutualOnly) links = links.filter((l) => l.m || (S.routeHi && S.routeHi.links.has(linkKey(l.source, l.target))));

    const adj = new Map();
    for (const id of keep.keys()) adj.set(id, new Set());
    for (const l of links) { adj.get(l.source).add(l.target); adj.get(l.target).add(l.source); }

    let nodes = [...keep.values()].filter(visible);
    if (view.mutualOnly) nodes = nodes.filter((n) => adj.get(n.id).size || n.id === rootId());

    // new people appear next to someone they're connected to, not at the origin
    for (const n of nodes) {
      if (n.x !== undefined) continue;
      for (const nb of adj.get(n.id)) {
        const m = keep.get(nb);
        if (m && m.x !== undefined) { n.x = m.x + (Math.random() - 0.5) * 50; n.y = m.y + (Math.random() - 0.5) * 50; break; }
      }
    }

    S.nodes = keep;
    S.adj = adj;
    if (view.colorBy === "cluster") computeClusters(nodes, adj);
    Graph.graphData({ nodes, links: links.map((l) => ({ source: l.source, target: l.target, m: l.m })) });

    if (S.selected && keep.has(S.selected.id)) S.selected = keep.get(S.selected.id);
    if (S.hover && !keep.has(S.hover.id)) S.hover = null;
    updateHighlight();
    renderLegend();

    const hidden = Math.max(0, (data.total || 0) - nodes.length);
    $("#counter").textContent = nodes.length
      ? `${plural(nodes.length, "person", "people")} on the map` + (hidden ? ` · ${fmt(hidden)} more found` : "")
      : "";
  }

  let graphBusy = false, graphAgain = false;
  async function refreshGraph(force = false) {
    if (!S.from) return;
    if (graphBusy) { graphAgain = graphAgain || force; return; }
    graphBusy = true;
    try {
      const q = new URLSearchParams({ root: S.from.pk, min_degree: view.minDeg, max_nodes: view.maxNodes });
      if (S.focusId) q.set("focus", S.focusId);
      if (S.routeHi) q.set("extra", S.routeHi.ids.join(","));
      const g = await api(`/api/graph?${q}`);
      if (force || g.version !== S.version) {
        S.version = g.version;
        S.raw = g;
        const firstLoad = !S.nodes.size;
        rebuild();
        if (firstLoad && !S.routeHi) {
          // big graphs take a while to settle; frame early instead of waiting for the layout to stop
          for (const t of [900, 2500]) setTimeout(() => { if (!S.userMoved && !S.routeHi) { S.fitted = true; S.fittedCount = Graph.graphData().nodes.length; fitTo(() => true); } }, t);
        }
      }
    } catch (e) {
      console.warn(e);
    } finally {
      graphBusy = false;
      if (graphAgain) { graphAgain = false; refreshGraph(true); }
    }
  }

  // ---------------------------------------------------------------- camera
  // The sidebar covers the left of the canvas, so frame content in the visible area.
  function obstruction() {
    const sb = $("#sidebar");
    if (sb.classList.contains("collapsed")) return { x: 0, y: 0 };
    if (innerWidth <= 760) return { x: 0, y: sb.offsetHeight + 8 };
    return { x: sb.offsetWidth + 12, y: 0 };
  }
  function fitTo(filter, duration = 650) {
    const pts = Graph.graphData().nodes.filter((n) => n.x != null && filter(n));
    if (!pts.length) return;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const n of pts) { x0 = Math.min(x0, n.x); y0 = Math.min(y0, n.y); x1 = Math.max(x1, n.x); y1 = Math.max(y1, n.y); }
    const ob = obstruction(), pad = Math.min(90, innerWidth * 0.06);
    const w = Math.max(innerWidth - ob.x - pad * 2, 120), h = Math.max(innerHeight - ob.y - pad * 2, 120);
    const k = Math.max(0.15, Math.min(2.6, Math.min(w / Math.max(x1 - x0, 1), h / Math.max(y1 - y0, 1))));
    flyTo((x0 + x1) / 2, (y0 + y1) / 2, k, duration);
  }
  function flyTo(x, y, k = Graph.zoom(), duration = 650) {
    const ob = obstruction();
    // shift the camera so (x,y) lands in the middle of the unobstructed area
    Graph.centerAt(x - ob.x / 2 / k, y + ob.y / 2 / k, ms(duration));
    Graph.zoom(k, ms(duration));
  }
  function fitRoute() {
    if (S.routeHi) fitTo((n) => S.routeHi.nodes.get(n.id) === S.route.active);
  }

  // ================================================================= sidebar views
  const mainView = $("#view-main"), personView = $("#view-person");

  function renderMain() {
    if (!S.loggedIn) { mainView.innerHTML = signInHTML(); bindSignIn(mainView); return; }
    if (S.route) { renderRoute(); return; }
    renderExplore();
  }

  function signInHTML() {
    const s = S.status && S.status.session;
    const busy = s && s.logging_in;
    return `<div class="empty-state">
      <div class="es-icon">${ICON.lock}</div>
      <h4>Sign in to ${LINKEDIN ? "LinkedIn" : "Instagram"}</h4>
      <p>${busy ? esc(s.status || "Waiting for you to finish signing in…") : `Sign in in the browser window to load your ${LINKEDIN ? "connections" : "follower lists"}. Everything stays on this computer.`}</p>
      <button class="btn primary block" data-act="login" ${busy ? "disabled" : ""}>${busy ? "Signing in…" : "Sign In"}</button>
      ${s && s.error ? `<p class="note error">${esc(s.error)}</p>` : ""}
    </div>`;
  }
  function bindSignIn(root) {
    const b = $('[data-act="login"]', root);
    if (b) b.onclick = async () => { b.disabled = true; await post("/api/login").catch((e) => toast(e.message, true)); pollStatus(); };
  }

  // ---------------------------------------------------------------- explore
  function relLabel(rel, whoIsRoot) {
    const you = whoIsRoot;
    if (LINKEDIN) return "Connection";
    if (rel === "mutual") return "Mutual";
    if (rel === "follows") return `${you} follow${you === "You" ? "" : "s"}`;
    if (rel === "followed_by") return `Follows ${you === "You" ? "you" : you}`;
    return "";
  }
  const rootIsMe = () => S.me && S.from && S.from.pk === S.me.pk;

  function renderExplore() {
    const f = S.from;
    if (!f) {
      mainView.innerHTML = `<div class="empty-state"><div class="es-icon">${ICON.noroute}</div><h4>Where to start?</h4><p>${LINKEDIN ? "Loading your LinkedIn account…" : "Enter your username in <b>From</b> to see your followers and following."}</p></div>`;
      return;
    }
    const loadingLists = !f.crawled && (!LINKEDIN || S.status?.crawl.running);
    const c = S.conns;
    const list = c.pk === f.pk && c.list ? c.list : null;
    const counts = { all: 0, mutual: 0, follows: 0, followed_by: 0 };
    if (list) for (const x of list) { counts.all++; counts[x.rel]++; }
    const who = rootIsMe() ? "You" : "@" + f.username;

    let listHTML;
    if (loadingLists) {
      listHTML = `<p class="note">Loading ${rootIsMe() ? "your" : "@" + esc(f.username) + "’s"} ${LINKEDIN ? "connections" : "followers &amp; following"}…</p>` + `<div class="skeleton"></div>`.repeat(3);
    } else if (!list) {
      listHTML = `<div class="skeleton"></div>`.repeat(2);
    } else {
      const q = c.q.toLowerCase();
      const rows = list.filter((x) => (c.filter === "all" || x.rel === c.filter) && (!q || (x.username || "").includes(q) || (x.full_name || "").toLowerCase().includes(q)));
      listHTML = rows.length
        ? `<ul class="list">${rows.slice(0, c.limit).map((x) => `
            <li data-pk="${esc(x.pk)}">${avatar(x.pk, x.username)}
              <div class="li-text"><div class="li-title">${esc(x.username)}</div><div class="li-sub">${esc(x.full_name) || "&nbsp;"}</div></div>
              <span class="li-tag ${x.rel === "mutual" ? "mutual" : ""}">${esc(relLabel(x.rel, who))}</span>${ICON.chev}
            </li>`).join("")}</ul>
           ${rows.length > c.limit ? `<button class="btn block" data-act="more" style="margin-top:8px">Show ${fmt(Math.min(150, rows.length - c.limit))} more</button>` : ""}`
        : `<p class="note">No one matches.</p>`;
    }

    mainView.innerHTML = `
      <div class="profile">${avatar(f.pk, f.username, "lg")}
        <div class="p-text"><div class="p-name">${esc(f.full_name || f.username)}</div>
        <div class="p-handle"><a href="${profileURL(f.username)}" target="_blank" rel="noopener">@${esc(f.username)}</a>${rootIsMe() ? " · You" : ""}</div></div>
      </div>
      ${f.status === "partial" ? `<p class="note warn">${LINKEDIN ? "Showing the visible connections loaded so far. LinkedIn may limit additional results." : "Followers list is still pending — Instagram is rate-limiting it. Showing following for now."}</p>` : ""}
      ${f.status === "skipped" ? `<p class="note warn">This account is private, so its lists can't be read.</p>` : ""}
      ${LINKEDIN && f.status === "error" ? `<p class="note error">${esc(f.note || "Connection loading stopped. Expand this profile to retry.")}</p>` : ""}
      <div class="section-head"><h3>Connections</h3><span>${list ? fmt(counts.all) : ""}</span></div>
      <div class="filter-row">
        <div class="segmented small" id="conn-filter" role="radiogroup" aria-label="Filter connections">
          <span class="seg-thumb"></span>
          <button type="button" role="radio" data-v="all">All</button>
          <button type="button" role="radio" data-v="mutual">${LINKEDIN ? "Connections" : "Mutual"}${list ? " " + fmt(counts.mutual) : ""}</button>
          <button type="button" role="radio" data-v="follows">Following</button>
          <button type="button" role="radio" data-v="followed_by">Followers</button>
        </div>
      </div>
      <div class="search-field">${ICON.search}<input id="conn-q" type="search" placeholder="Filter" value="${esc(c.q)}" spellcheck="false"></div>
      <div id="conn-list">${listHTML}</div>`;

    if (LINKEDIN) $("#conn-filter").hidden = true;
    setupSegmented($("#conn-filter"), c.filter, (v) => { c.filter = v; c.limit = 150; renderExplore(); });
    const qi = $("#conn-q");
    qi.oninput = () => { c.q = qi.value; c.limit = 150; const pos = qi.selectionStart; renderExplore(); const n = $("#conn-q"); n.focus(); n.setSelectionRange(pos, pos); };
    $$("#conn-list li[data-pk]").forEach((li) => (li.onclick = () => openPerson(li.dataset.pk)));
    const more = $('[data-act="more"]', mainView);
    if (more) more.onclick = () => { c.limit += 150; renderExplore(); };
  }

  async function loadConnections(pk) {
    const c = S.conns;
    if (c.loading) return;
    c.loading = true;
    try {
      const r = await api(`/api/connections/${pk}`);
      if (c.pk !== pk) { c.filter = "all"; c.q = ""; c.limit = 150; }
      c.pk = pk;
      c.list = r.connections;
    } catch (e) { console.warn(e); }
    finally { c.loading = false; }
    if (!S.route) renderExplore();
  }

  // ---------------------------------------------------------------- route
  const REL_TEXT = {
    mutual: (a, b) => LINKEDIN ? `${a} is connected to ${b}` : `${a} and ${b} follow each other`,
    follows: (a, b) => LINKEDIN ? `${a} is connected to ${b}` : `${a} follows ${b}`,
    followed_by: (a, b) => LINKEDIN ? `${a} is connected to ${b}` : `${a} is followed by ${b}`,
  };

  function renderRoute() {
    const R = S.route;
    const back = `<button class="back" data-act="clear-route">${ICON.back}<span>${S.from ? "@" + esc(S.from.username) + "’s connections" : "Back"}</span></button>`;
    if (R.loading) {
      const st = S.status && S.status.crawl;
      const who = st && st.inflight.length ? `Fetching ${st.inflight.slice(0, 2).map((u) => "@" + u).join(", ")}…` : R.deepening ? "Looking further out…" : "Finding the best route…";
      mainView.innerHTML = `${back}<p class="note">${esc(who)}</p><div class="skeleton" style="height:96px"></div><div class="skeleton"></div><div class="skeleton"></div>`;
      bindRouteBack();
      return;
    }
    if (R.error) {
      mainView.innerHTML = `${back}<div class="empty-state"><div class="es-icon">${ICON.noroute}</div><h4>Couldn’t search</h4><p>${esc(R.error)}</p></div>`;
      bindRouteBack();
      return;
    }
    const res = R.result;
    if (!res.found) {
      mainView.innerHTML = `${back}
        <div class="empty-state">
          <div class="es-icon">${ICON.noroute}</div>
          <h4>No route yet</h4>
          <p>${esc(res.message)}</p>
          ${res.can_deepen ? `<button class="btn primary block" data-act="deepen">Search Deeper</button>
          <p class="note">Fetches the lists of about 8 people close to @${esc(res.origin.username)} and @${esc(res.destination.username)}, then tries again. You can repeat this.</p>` : ""}
          ${S.mode === "mutual" ? `<button class="btn block" data-act="any" style="margin-top:8px">Try any connection</button>` : ""}
        </div>`;
      bindRouteBack();
      const d = $('[data-act="deepen"]', mainView);
      if (d) d.onclick = () => runRoute(true);
      const a = $('[data-act="any"]', mainView);
      if (a) a.onclick = () => { setMode("any"); runRoute(); };
      return;
    }

    const routes = res.routes;
    const card = (r, i) => {
      const mids = r.steps.slice(1, -1);
      const via = mids.length ? "via " + mids.map((s) => "@" + s.username).join(" → ") : "Direct connection";
      const allMutual = r.steps.slice(1).every((s) => s.rel === "mutual");
      const steps = i === R.active ? `<ol class="steps">${r.steps.map((s, j) => {
        const next = r.steps[j + 1];
        const name = j === 0 && rootIsMe() ? "You" : "@" + s.username;
        const nextName = next ? "@" + next.username : "";
        return `<li class="step" data-pk="${esc(s.pk)}">
          <div class="step-node">${avatar(s.pk, s.username, "sm")}${next ? `<span class="step-line ${next.rel === "mutual" ? "" : "oneway"}"></span>` : ""}</div>
          <div class="step-body"><div class="step-title">${esc(name)}${j === r.steps.length - 1 ? " 📍" : ""}</div>
            ${LINKEDIN ? `<div class="li-sub">${esc(s.full_name)}</div>` : ""}
            ${next ? `<div class="step-rel">${esc(REL_TEXT[next.rel](j === 0 && rootIsMe() ? "You" : name, nextName).replace(/^You follows/, "You follow").replace(/^You is followed/, "You are followed"))}</div>` : ""}
          </div></li>`;
      }).join("")}</ol>` : "";
      return `<div class="route-card ${i === R.active ? "active" : ""}" data-i="${i}" role="button" tabindex="0" aria-pressed="${i === R.active}">
        <div class="rc-top"><span class="rc-hops">${r.hops}</span><span class="rc-unit">${r.hops === 1 ? "step" : "steps"}</span>
          ${i === 0 ? `<span class="rc-tag">${allMutual ? (LINKEDIN ? "Best · connections" : "Best · all mutual") : "Best"}</span>` : allMutual ? `<span class="rc-tag">${LINKEDIN ? "Connections" : "All mutual"}</span>` : ""}</div>
        <div class="rc-sub">${esc(via)}</div>${steps}</div>`;
    };
    mainView.innerHTML = `${back}
      <div class="section-head" style="margin-top:4px"><h3>${routes.length > 1 ? "Routes" : "Route"} to @${esc(res.destination.username)}</h3>
      <span>${res.fetched ? `fetched ${plural(res.fetched, "account", "accounts")}` : ""}</span></div>
      ${routes.map(card).join("")}
      <p class="note">${LINKEDIN ? "Lines show connections returned by LinkedIn." : "Solid lines: they follow each other. Dashed: a one-way follow. Routes prefer mutual follows."}</p>`;
    bindRouteBack();
    $$(".route-card", mainView).forEach((c) => {
      const pick = () => { const i = +c.dataset.i; if (i !== S.route.active) { S.route.active = i; renderRoute(); redraw(); fitRoute(); } };
      c.onclick = (e) => { if (!e.target.closest(".step")) pick(); };
      c.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } };
    });
    $$(".step", mainView).forEach((s) => (s.onclick = () => openPerson(s.dataset.pk)));
  }
  function bindRouteBack() {
    const b = $('[data-act="clear-route"]', mainView);
    if (b) b.onclick = () => { $("#to").value = ""; clearRoute(); };
  }

  async function runRoute(deepen = false) {
    const from = cleanName($("#from").value) || (S.me && S.me.username);
    const to = cleanName($("#to").value);
    if (!from) { $("#from").focus(); return; }
    if (!to) { clearRoute(); if (!S.from || S.from.username !== from) await setFrom(from); return; }
    closeSuggest();
    closePerson(true);
    S.route = { loading: true, deepening: deepen, active: 0, result: deepen && S.route ? S.route.result : null };
    renderMain();
    updateHash();
    try {
      const res = await post("/api/route", { origin: from, destination: to, mutual_only: S.mode === "mutual", deepen });
      if (cleanName($("#to").value) !== to) return; // user moved on
      S.route = { loading: false, active: 0, result: res };
      $("#from").value = res.origin.username;
      $("#to").value = res.destination.username;
      if (!S.from || S.from.pk !== res.origin.pk) { S.from = res.origin; loadConnections(res.origin.pk); S.fitted = true; }
      else S.from = res.origin;
      if (res.found) {
        const nodes = new Map(), links = new Map();
        res.routes.forEach((r, i) => {
          for (let j = 0; j < r.steps.length; j++) {
            const pk = r.steps[j].pk;
            if (!nodes.has(pk)) nodes.set(pk, i);
            if (j) { const k = linkKey(r.steps[j - 1].pk, pk); if (!links.has(k)) links.set(k, i); }
          }
          // a node shared with the best route counts as on the best route
        });
        for (const s of res.routes[0].steps) nodes.set(s.pk, 0);
        S.routeHi = { nodes, links, ids: [...nodes.keys()] };
        S.pendingFit = fitRoute;
        await refreshGraph(true);
        for (const t of [350, 1500]) setTimeout(fitRoute, t);
      } else {
        // no route yet: keep both ends on the map and frame them
        S.routeHi = null;
        S.focusId = res.destination.pk;
        await refreshGraph(true);
        const ends = new Set([res.origin.pk, res.destination.pk]);
        for (const t of [400, 1500]) setTimeout(() => fitTo((n) => ends.has(n.id)), t);
      }
    } catch (e) {
      S.route = { loading: false, active: 0, error: e.message };
      if (e.status === 401) pollStatus();
    }
    renderMain();
  }

  function clearRoute() {
    const had = !!S.route;
    if (S.route && S.route.result && S.focusId === S.route.result.destination.pk) S.focusId = null;
    S.route = null;
    S.routeHi = null;
    updateHash();
    renderMain();
    if (had) { refreshGraph(true); setTimeout(() => fitTo(() => true), 400); }
  }

  // ---------------------------------------------------------------- person (pushed view)
  function personData(pk) {
    const n = S.nodes.get(pk);
    if (n) return n;
    const c = S.conns.list && S.conns.list.find((x) => x.pk === pk);
    if (c) return { id: pk, u: c.username, n: c.full_name, d: c.pk === rootId() ? 0 : 1, r: c.rel, c: c.crawled, s: c.crawled ? "done" : "seen", p: c.private, v: c.verified, deg: c.deg };
    return null;
  }

  function openPerson(pk) {
    const n = personData(pk);
    if (!n) return;
    S.selected = S.nodes.get(pk) || n;
    const prevFocus = S.focusId;
    S.focusId = pk;
    renderPerson();
    personView.classList.remove("offscreen");
    mainView.classList.add("behind");
    updateHighlight();
    const fly = () => { const m = S.nodes.get(pk); if (m && m.x != null) flyTo(m.x, m.y, Math.max(Graph.zoom(), 1.6)); };
    if (prevFocus !== pk) {
      refreshGraph(true).then(() => { S.selected = S.nodes.get(pk) || S.selected; renderPerson(); updateHighlight(); fly(); setTimeout(fly, 900); });
    } else fly();
  }

  function closePerson(silent = false) {
    if (!S.selected && personView.classList.contains("offscreen")) return;
    S.selected = null;
    const hadFocus = S.focusId;
    S.focusId = null;
    personView.classList.add("offscreen");
    mainView.classList.remove("behind");
    updateHighlight();
    if (hadFocus && !silent) refreshGraph(true);
  }

  function renderPerson() {
    const n = S.selected;
    if (!n) return;
    const isRoot = n.id === rootId();
    const dk = degKey(n.d);
    const root = S.from;
    const rootName = rootIsMe() ? "you" : "@" + (root ? root.username : "");
    const degText = isRoot ? (rootIsMe() ? "You" : "From") : dk === "u" ? `Not linked to ${rootName} yet` : `${DEGREES.find((x) => x.key === dk).label} degree from ${rootName}`;
    const relText = LINKEDIN ? relLabel(n.r) : n.r === "mutual" ? `Mutual with ${rootName}` : n.r === "follows" ? (rootIsMe() ? "You follow them" : `${rootName} follows them`) : n.r === "followed_by" ? `Follows ${rootName}` : "";
    const busy = S.inflight.has(n.id) || (S.status && S.status.crawl.expanding.includes(n.u));
    const expandLabel = LINKEDIN ? (busy ? "Fetching…" : n.p ? "Unavailable" : n.s === "done" ? "Expanded" : n.s === "partial" ? "Retry" : "Expand") : n.s === "done" ? "Expanded" : busy ? "Expanding…" : n.s === "partial" ? "Followers" : n.s === "skipped" ? "Private" : "Expand";
    const expandDisabled = LINKEDIN ? (busy || n.p || n.s === "done") : n.s === "done" || busy;
    const nbrs = [...(S.adj.get(n.id) || [])].map((id) => S.nodes.get(id)).filter(Boolean).sort((a, b) => (a.d - b.d) || (b.c - a.c) || (b.deg - a.deg));

    personView.innerHTML = `
      <button class="back" data-act="back">${ICON.back}<span>${S.route ? "Route" : root ? "@" + esc(root.username) : "Back"}</span></button>
      <div class="profile">${avatar(n.id, n.u, "lg")}
        <div class="p-text"><div class="p-name">${esc(n.n || n.u)}</div>
        <div class="p-handle"><a href="${profileURL(n.u)}" target="_blank" rel="noopener">@${esc(n.u)}</a></div></div>
      </div>
      <div class="badges">
        <span class="badge" style="background:${DEG_COLOR[isRoot ? "0" : dk]}26;color:${DEG_COLOR[isRoot ? "0" : dk]}">${esc(degText)}</span>
        ${relText ? `<span class="badge tint">${esc(relText)}</span>` : ""}
        ${n.p ? `<span class="badge">Private</span>` : ""}${n.v ? `<span class="badge">Verified</span>` : ""}
      </div>
      <div class="actions">
        ${isRoot ? "" : `<button class="action primary" data-act="directions">${ICON.route}<span>Directions</span></button>`}
        <button class="action" data-act="expand" ${expandDisabled ? "disabled" : ""} title="${LINKEDIN ? "Load connections visible to your LinkedIn account" : "Fetch their followers &amp; following"}">${ICON.expand}<span>${expandLabel}</span></button>
        ${isRoot ? "" : `<button class="action" data-act="explore" title="Make them the From">${ICON.center}<span>Start here</span></button>`}
        <a class="action" href="${profileURL(n.u)}" target="_blank" rel="noopener">${ICON.ig}<span>Profile</span></a>
      </div>
      ${n.s === "skipped" ? `<p class="note">${LINKEDIN ? "LinkedIn did not expose this connection list to your account." : "Their lists can’t be read (private account you don’t follow)."}</p>` : ""}
      <div class="section-head"><h3>On the map</h3><span>${fmt(nbrs.length)} connected</span></div>
      ${nbrs.length ? `<ul class="list">${nbrs.slice(0, 120).map((m) => `
        <li data-pk="${esc(m.id)}">${avatar(m.id, m.u)}
          <div class="li-text"><div class="li-title">${esc(m.u)}</div><div class="li-sub">${esc(m.n) || "&nbsp;"}</div></div>
          <span class="sw-dot" style="width:9px;height:9px;border-radius:50%;background:${nodeColor(m)}"></span>${ICON.chev}</li>`).join("")}</ul>`
        : `<p class="note">${n.c ? "No one else on the map is connected to them." : (LINKEDIN ? "Expand to load their visible LinkedIn connections." : "Expand them to load their followers &amp; following.")}</p>`}`;

    $('[data-act="back"]', personView).onclick = () => closePerson();
    const dir = $('[data-act="directions"]', personView);
    if (dir) dir.onclick = () => { $("#to").value = n.u; if (!$("#from").value && S.me) $("#from").value = S.me.username; runRoute(); };
    $('[data-act="expand"]', personView).onclick = () => expand(n.id);
    const ex = $('[data-act="explore"]', personView);
    if (ex) ex.onclick = () => { $("#from").value = n.u; $("#to").value = ""; closePerson(true); clearRoute(); setFrom(n.u); };
    $$("li[data-pk]", personView).forEach((li) => (li.onclick = () => openPerson(li.dataset.pk)));
  }

  async function expand(pk) {

    try {
      const n = personData(pk);
      const r = await post("/api/expand", { pk });
      toast(r.queued ? `Expanding @${n ? n.u : pk}…` : n && n.c ? `@${n.u} is already expanded` : "Already in progress");
      pollStatus();
    } catch (e) { toast(e.message, true); }
  }

  // ================================================================= From / To
  async function setFrom(username) {
    const name = cleanName(username);
    if (!name) return;
    try {
      const r = await post("/api/explore", { username: name });
      const changed = !S.from || S.from.pk !== r.user.pk;
      S.from = r.user;
      $("#from").value = r.user.username;
      save("from", r.user.username);
      if (changed) {
        S.nodes = new Map(); S.cluster = new Map(); S.version = ""; S.fitted = false; S.fittedCount = 0; S.userMoved = false;
        S.conns = { pk: null, list: null, filter: "all", q: "", limit: 150, loading: false };
        closePerson(true);
      }
      updateHash();
      renderMain();
      loadConnections(r.user.pk);
      await refreshGraph(true);
      if (r.queued) pollStatus();
    } catch (e) {
      toast(e.message, true);
      if (e.status === 401) pollStatus();
    }
  }

  function setMode(v) {
    S.mode = v;
    setupSegmented($("#route-mode"), v, onModeChange);
  }
  function onModeChange(v) { S.mode = v; if (cleanName($("#to").value)) runRoute(); else updateHash(); }

  $("#directions").onsubmit = (e) => {
    e.preventDefault();
    const sel = $(".sg-item[aria-selected='true']", $("#suggest"));
    if (sel && !$("#suggest").hidden) { pickSuggestion(sel); return; }
    runRoute();
  };
  $("#from").addEventListener("change", () => { if (!cleanName($("#to").value)) setFrom($("#from").value); });
  $("#to").addEventListener("search", () => { if (!$("#to").value) clearRoute(); });
  $("#swap").onclick = () => {
    const a = $("#from"), b = $("#to");
    if (!b.value.trim()) { toast("Enter someone in To first"); b.focus(); return; }
    [a.value, b.value] = [b.value, a.value];
    runRoute();
  };

  // ---------------------------------------------------------------- suggestions
  let sgField = null, sgIndex = 0;
  function suggestions(q) {
    q = cleanName(q);
    const seen = new Set(), out = [];
    const add = (pk, u, n, deg, sub) => { if (!u || seen.has(u)) return; seen.add(u); out.push({ pk, u, n, deg, sub }); };
    const pool = [];
    for (const n of S.nodes.values()) if (n.u) pool.push({ pk: n.id, u: n.u, n: n.n, deg: n.deg, d: n.d });
    if (S.conns.list) for (const c of S.conns.list) pool.push({ pk: c.pk, u: c.username, n: c.full_name, deg: c.deg, d: 1 });
    if (S.me && S.me.username) pool.push({ pk: S.me.pk, u: S.me.username, n: "You", deg: 1e6, d: 0 });
    const score = (x) => {
      const u = x.u.toLowerCase(), nm = (x.n || "").toLowerCase();
      if (!q) return 0;
      if (u === q) return 1000;
      if (u.startsWith(q)) return 500 - u.length;
      if (u.includes(q)) return 200 - u.length;
      if (nm.includes(q)) return 100;
      return -1;
    };
    pool.map((x) => [score(x), x]).filter(([s]) => s >= 0).sort((a, b) => b[0] - a[0] || b[1].deg - a[1].deg)
      .slice(0, 40).forEach(([, x]) => add(x.pk, x.u, x.n, x.deg, x.d === 0 ? "" : DEGREES.find((d) => d.key === degKey(x.d)).label + " degree"));
    return out.slice(0, 7);
  }
  function openSuggest(field) {
    sgField = field;
    const q = field.value;
    const items = suggestions(q);
    const box = $("#suggest");
    const typed = cleanName(q);
    const exact = items.some((x) => x.u === typed);
    if (!items.length && !typed) { closeSuggest(); return; }
    let html = items.map((x) => `<div class="sg-item" role="option" data-u="${esc(x.u)}">${avatar(x.pk, x.u, "sm")}
      <div class="sg-text"><div class="li-title">${esc(x.u)}</div><div class="li-sub">${esc(x.n || "")}${x.sub ? (x.n ? " · " : "") + esc(x.sub) : ""}</div></div></div>`).join("");
    if (!LINKEDIN && typed && !exact && /^[a-z0-9._]{1,30}$/.test(typed)) {
      html += `<div class="sg-item" role="option" data-u="${esc(typed)}"><span class="avatar sm" style="background:var(--fill)">${ICON.search.replace("<svg", '<svg style="width:14px;height:14px;color:var(--label-2)"')}</span>
        <div class="sg-text"><div class="li-title">@${esc(typed)}</div><div class="li-sub">Look up on Instagram</div></div></div>`;
    }
    if (LINKEDIN && typed && !exact) html = `<div class="sg-item" role="option" data-u="${esc(typed)}"><div class="sg-text"><div class="li-title">Find ${esc(typed)}</div><div class="li-sub">LinkedIn profile</div></div></div>` + html;
    box.innerHTML = html;
    box.style.top = LINKEDIN ? "100%" : field.id === "from" ? "58px" : "";
    box.hidden = false;
    sgIndex = 0;
    markSuggestion();
    $$(".sg-item", box).forEach((it) => it.addEventListener("pointerdown", (e) => { e.preventDefault(); pickSuggestion(it); }));
  }
  function markSuggestion() { $$(".sg-item", $("#suggest")).forEach((it, i) => it.setAttribute("aria-selected", String(i === sgIndex))); }
  function closeSuggest() { $("#suggest").hidden = true; sgField = null; }
  function pickSuggestion(it) {
    const field = sgField;
    if (!field) return;
    field.value = it.dataset.u;
    closeSuggest();
    if (field.id === "from" && !cleanName($("#to").value)) setFrom(field.value);
    else if (field.id === "to" || cleanName($("#to").value)) runRoute();
  }
  for (const f of [$("#from"), $("#to")]) {
    f.addEventListener("input", () => openSuggest(f));
    f.addEventListener("focus", () => { if (f.value) openSuggest(f); });
    f.addEventListener("blur", () => setTimeout(() => { if (sgField === f) closeSuggest(); }, 120));
    f.addEventListener("keydown", (e) => {
      const box = $("#suggest");
      if (box.hidden) return;
      const n = $$(".sg-item", box).length;
      if (e.key === "ArrowDown") { e.preventDefault(); sgIndex = (sgIndex + 1) % n; markSuggestion(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); sgIndex = (sgIndex - 1 + n) % n; markSuggestion(); }
      else if (e.key === "Escape") { closeSuggest(); }
    });
  }

  // ================================================================= segmented controls
  function setupSegmented(root, value, onChange) {
    if (!root) return;
    const btns = $$("button", root);
    const thumb = $(".seg-thumb", root);
    const place = (b, animate) => {
      if (!b || !thumb) return;
      if (!animate) thumb.style.transition = "none";
      thumb.style.width = b.offsetWidth + "px";
      thumb.style.transform = `translateX(${b.offsetLeft - 2}px)`;
      if (!animate) { thumb.offsetWidth; thumb.style.transition = ""; }
    };
    const select = (v, animate) => {
      for (const b of btns) b.setAttribute("aria-checked", String(b.dataset.v === v));
      place(btns.find((b) => b.dataset.v === v), animate);
    };
    select(value, false);
    requestAnimationFrame(() => select(value, false));
    for (const b of btns) {
      b.onclick = () => { select(b.dataset.v, true); onChange(b.dataset.v); };
    }
    root._select = select;
  }

  // ================================================================= legend
  function renderLegend() {
    const box = $("#legend");
    if (view.colorBy !== "depth" || !S.from) {
      box.innerHTML = view.colorBy === "cluster" ? `<div class="lg-title">Colors · friend groups</div>` : "";
      return;
    }
    const counts = {};
    for (const n of S.nodes.values()) { const k = n.id === rootId() ? "0" : degKey(n.d); counts[k] = (counts[k] || 0) + 1; }
    box.innerHTML = `<div class="lg-title">Degree of connection</div>` + DEGREES.filter((x) => counts[x.key]).map((x) => {
      const off = view.hiddenDeg.has(x.key);
      const label = x.key === "0" ? (rootIsMe() ? "You" : "@" + S.from.username) : x.label;
      return `<button class="lg-row ${off ? "off" : ""}" data-k="${x.key}" ${x.key === "0" ? "disabled" : ""} title="${off ? "Show" : "Hide"} ${esc(label)}">
        <span class="sw" style="background:${x.color}"></span><span class="lg-l">${esc(label)}</span><span class="lg-c">${fmt(counts[x.key])}</span></button>`;
    }).join("");
    $$(".lg-row", box).forEach((b) => (b.onclick = () => {
      const k = b.dataset.k;
      view.hiddenDeg.has(k) ? view.hiddenDeg.delete(k) : view.hiddenDeg.add(k);
      save("hiddenDeg", [...view.hiddenDeg]);
      rebuild();
    }));
  }

  // ================================================================= map controls + layers
  $("#zoom-in").onclick = () => Graph.zoom(Graph.zoom() * 1.5, ms(250));
  $("#zoom-out").onclick = () => Graph.zoom(Graph.zoom() / 1.5, ms(250));
  $("#fit").onclick = () => (S.routeHi ? fitRoute() : fitTo(() => true));
  $("#locate").onclick = () => { const n = S.nodes.get(rootId()); if (n) flyTo(n.x, n.y, Math.max(Graph.zoom(), 1.5)); };

  const layers = $("#layers"), layersBtn = $("#layers-btn");
  function toggleLayers(open = layers.hidden) {
    layers.hidden = !open;
    layersBtn.setAttribute("aria-expanded", String(open));
    if (open) { setupSegmented($("#color-by"), view.colorBy, onColorBy); setupSegmented($("#theme"), view.theme, onTheme); }
  }
  layersBtn.onclick = (e) => { e.stopPropagation(); toggleLayers(); };
  document.addEventListener("pointerdown", (e) => {
    if (!layers.hidden && !layers.contains(e.target) && !layersBtn.contains(e.target)) toggleLayers(false);
  });
  function onColorBy(v) { view.colorBy = v; save("colorBy", v); if (v === "cluster") rebuild(); else { redraw(); renderLegend(); } }
  function onTheme(v) { view.theme = v; save("theme", v); applyTheme(); }

  const minDeg = $("#minDeg"), maxNodes = $("#maxNodes"), mutualOnly = $("#mutualOnly"), showNames = $("#showNames");
  const minDegLabel = (v) => (+v === 0 ? "Off" : `${v}+ expanded people`);
  minDeg.value = view.minDeg; $("#minDegVal").textContent = minDegLabel(view.minDeg);
  maxNodes.value = String(view.maxNodes); mutualOnly.checked = view.mutualOnly; showNames.checked = view.showNames;
  let minDegTimer;
  minDeg.oninput = () => {
    $("#minDegVal").textContent = minDegLabel(minDeg.value);
    clearTimeout(minDegTimer);
    minDegTimer = setTimeout(() => { view.minDeg = +minDeg.value; save("minDeg", view.minDeg); refreshGraph(true); }, 200);
  };
  maxNodes.onchange = () => { view.maxNodes = +maxNodes.value; save("maxNodes", view.maxNodes); refreshGraph(true); };
  mutualOnly.onchange = () => { view.mutualOnly = mutualOnly.checked; save("mutualOnly", view.mutualOnly); rebuild(); };
  showNames.onchange = () => { view.showNames = showNames.checked; save("showNames", view.showNames); redraw(); };

  // ================================================================= sidebar collapse
  function setCollapsed(c) {
    $("#sidebar").classList.toggle("collapsed", c);
    document.body.classList.toggle("sb-collapsed", c);
    $("#expand-sidebar").classList.toggle("hidden", !c || innerWidth <= 760);
    save("collapsed", c);
  }
  $("#collapse").onclick = () => setCollapsed(true);
  $("#expand-sidebar").onclick = () => setCollapsed(false);

  // ================================================================= settings modal
  const FIELDS = ["max_per_list", "concurrency", "delay_ms", "depth", "max_accounts"];
  const CHECKS = ["include_following", "include_followers", "skip_verified"];
  const opts = load("opts", null);
  if (opts) {
    for (const f of FIELDS) if (opts[f] != null) $("#" + f).value = opts[f];
    for (const f of CHECKS) if (opts[f] != null) $("#" + f).checked = opts[f];
  }
  function readOpts() {
    const o = {};
    for (const f of FIELDS) o[f] = +$("#" + f).value;
    for (const f of CHECKS) o[f] = $("#" + f).checked;
    return o;
  }
  async function pushSettings() {
    const o = readOpts();
    save("opts", o);
    await post("/api/settings", o).catch(() => {});
  }
  for (const f of [...FIELDS, ...CHECKS]) $("#" + f).addEventListener("change", pushSettings);

  const modal = $("#settings"), scrim = $("#scrim");
  let lastFocus = null;
  function openSettings() {
    lastFocus = document.activeElement;
    renderAccount();
    modal.hidden = false; scrim.hidden = false;
    $("[data-close]", modal).focus();
  }
  function closeSettings() {
    modal.hidden = true; scrim.hidden = true;
    if (lastFocus) lastFocus.focus();
  }
  $("#account-btn").onclick = openSettings;
  scrim.onclick = closeSettings;
  $("[data-close]", modal).onclick = closeSettings;

  function renderAccount() {
    const s = S.status && S.status.session;
    const box = $("#account-group");
    if (!s) return;
    if (s.logged_in) {
      box.innerHTML = `<div class="g-row"><span>Signed in${s.username ? ` as <b>@${esc(s.username)}</b>` : ""}</span><button class="btn destructive" data-act="logout">Sign Out</button></div>`;
    } else {
      box.innerHTML = `<div class="g-row"><span class="g-hint">${s.logging_in ? esc(s.status || "Signing in…") : "Not signed in"}</span><button class="btn primary" data-act="login" ${s.logging_in ? "disabled" : ""}>Sign In</button></div>`;
    }
    const b = $("[data-act]", box);
    b.onclick = async () => { b.disabled = true; await post(`/api/${b.dataset.act}`).catch((e) => toast(e.message, true)); await pollStatus(); renderAccount(); };
    const c = S.status.crawl;
    $("#data-summary").textContent = `${plural(c.users, "person", "people")} · ${fmt(c.done)} expanded · ${fmt(c.edges)} follow links`;
  }

  $("#auto-start").onclick = async () => {
    const name = cleanName($("#from").value) || (S.from && S.from.username);
    if (!name) { toast("Set From first", true); return; }
    await pushSettings();
    try {
      await post("/api/crawl/start", { url: name, ...readOpts() });
      closeSettings();
      toast(`Auto-exploring around @${name}`);
      pollStatus();
    } catch (e) { toast(e.message, true); }
  };
  $("#reset").onclick = async () => {
    if (!confirm("Erase the whole graph? Everything fetched so far will be deleted. This can't be undone.")) return;
    try {
      await post("/api/reset");
      if (LINKEDIN) { save("from", null); $("#from").value = ""; $("#to").value = ""; history.replaceState(null, "", location.pathname + location.search); }
      S.nodes.clear(); S.from = null; S.route = null; S.routeHi = null; S.selected = null; S.focusId = null;
      S.conns = { pk: null, list: null, filter: "all", q: "", limit: 150, loading: false };
      Graph.graphData({ nodes: [], links: [] });
      closeSettings();
      await boot();
    } catch (e) { toast(e.message, true); }
  };

  // ================================================================= status pill, toast
  let toastTimer;
  function toast(text, err = false) {
    const t = $("#toast");
    t.textContent = text;
    t.className = "material toast" + (err ? " error" : "");
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.hidden = true), 3400);
  }

  function renderStatus(c) {
    const pill = $("#status");
    let text = "", kind = "", busy = false;
    if (c.error && c.phase === "error") { text = c.error; kind = "error"; }
    else if (c.message) { text = c.message; kind = "warn"; busy = c.running; }
    else if (c.inflight.length || c.running) {
      busy = true;
      const who = c.inflight.slice(0, 2).map((u) => "@" + u).join(", ");
      text = who ? `Fetching ${who}${c.inflight.length > 2 ? ` +${c.inflight.length - 2}` : ""}` : "Working…";
      if (c.expanding.length) text += ` · ${c.expanding.length} queued`;
      if (c.rps) text += ` · ${c.rps.toFixed(1)} req/s`;
    }
    pill.hidden = !text;
    pill.className = "material status-pill " + kind + (busy ? "" : " idle");
    $("#status-text").textContent = text;
    $("#status-stop").hidden = !c.running;
  }
  $("#status-stop").onclick = async () => { await post("/api/crawl/stop").catch(() => {}); pollStatus(); };

  // ================================================================= polling
  let wasBusy = false, lastInflight = "", lastLinkedInEdges = -1;
  async function pollStatus() {
    let s;
    try { s = await api("/api/status"); }
    catch { renderStatus({ error: "Can’t reach the Instagraph server — is it still running?", phase: "error", inflight: [], expanding: [] }); return; }
    S.status = s;
    const ses = s.session;
    const wasLoggedIn = S.loggedIn;
    S.loggedIn = ses.logged_in;
    $("#account-dot").className = "dot " + (ses.logged_in ? "on" : ses.logging_in ? "busy" : "");
    $("#account-name").textContent = ses.logged_in ? (ses.username ? "@" + ses.username : "Signed in") : ses.logging_in ? "Signing in…" : "Sign in";
    if (!modal.hidden) renderAccount();
    renderStatus(s.crawl);

    const inf = s.crawl.inflight_pks.join(",") + "|" + s.crawl.expanding.join(",");
    if (inf !== lastInflight) {
      lastInflight = inf;
      S.inflight = new Set(s.crawl.inflight_pks);
      redraw();
      if (S.selected) renderPerson();
      if (S.route && S.route.loading) renderRoute();
    }
    const busy = s.crawl.running || s.crawl.inflight.length > 0;
    if (LINKEDIN && booted && ses.username && ses.username !== S.me?.username) {
      S.me = await api("/api/me");
      $("#from").value = S.me.username;
      $("#to").value = "";
      S.route = null; S.routeHi = null;
      await setFrom(S.me.username);
    }
    if (wasBusy && !busy) {
      // a crawl just settled: refresh the map, and the From's lists if they were loading
      refreshGraph(true);
      if (LINKEDIN && !S.from && ses.username) {
        S.me = await api("/api/me");
        $("#from").value = ses.username;
        await setFrom(ses.username);
      }
      if (S.from) {
        const u = await api(`/api/user/${S.from.pk}`).catch(() => null);
        if (u) { const was = S.from.crawled; S.from = u; if (!S.route && (!was || u.crawled)) loadConnections(u.pk); }
      }
    }
    if (LINKEDIN && S.from && s.crawl.edges !== lastLinkedInEdges) {
      lastLinkedInEdges = s.crawl.edges;
      await refreshGraph(true);
      if (!S.route) await loadConnections(S.from.pk);
    }
    if (LINKEDIN && !S.from && !S.route) renderMain();
    wasBusy = busy;

    if (wasLoggedIn && !S.loggedIn) { booted = false; S.from = null; S.me = null; S.route = null; S.routeHi = null; Graph.graphData({ nodes: [], links: [] }); }
    if (!wasLoggedIn && S.loggedIn) boot();
    else if (!S.loggedIn) renderMain();
  }

  // ================================================================= URL state (shareable, back-button friendly)
  function updateHash() {
    const p = new URLSearchParams();
    const f = cleanName($("#from").value), t = cleanName($("#to").value);
    if (f) p.set("from", f);
    if (t && S.route) p.set("to", t);
    if (S.mode === "mutual") p.set("mode", "mutual");
    const h = "#" + p.toString();
    if (location.hash !== h) history.replaceState(null, "", h === "#" ? location.pathname + location.search : h);
  }
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    return { from: p.get("from"), to: p.get("to"), mode: p.get("mode") };
  }

  // ================================================================= keyboard
  window.addEventListener("keydown", (e) => {
    const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName);
    if (e.key === "Escape") {
      if (!modal.hidden) return closeSettings();
      if (!layers.hidden) return toggleLayers(false);
      if (!$("#suggest").hidden) return closeSuggest();
      if (S.selected) return closePerson();
      if (S.route && !typing) { $("#to").value = ""; return clearRoute(); }
    }
    if (e.key === "/" && !typing) { e.preventDefault(); setCollapsed(false); $("#to").focus(); }
    if (e.key === "Tab" && !modal.hidden) {
      const f = $$("button, input, select, a[href], summary", modal).filter((x) => !x.disabled && x.offsetParent);
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });

  // ================================================================= boot
  window.addEventListener("resize", () => Graph.width(innerWidth).height(innerHeight));
  window.instagraph = { Graph, state: S };

  let booted = false;
  async function boot() {
    if (!S.loggedIn) { renderMain(); return; }
    if (booted && S.from) return;
    booted = true;
    if (LINKEDIN) renderMain();
    pushSettings();
    const h = readHash();
    if (h.mode === "mutual") S.mode = "mutual";
    setupSegmented($("#route-mode"), S.mode, onModeChange);
    S.me = await api("/api/me").catch(() => null);
    let from = LINKEDIN ? (S.me?.username || h.from || load("from", null)) : (h.from || load("from", null) || S.me?.username);
    if (!from) { renderMain(); $("#from").focus(); return; }
    $("#from").value = from;
    await setFrom(from);
    if (h.to) { $("#to").value = h.to; runRoute(); }
  }

  for (const a of $$("[data-network]")) a.setAttribute("aria-current", a.dataset.network === (LINKEDIN ? "linkedin" : "instagram") ? "page" : "false");
  if (LINKEDIN) {
    document.title = "Instagraph · LinkedIn";
    $("#from").placeholder = "From — LinkedIn profile";
    $("#to").placeholder = "To — LinkedIn profile";
    $("#settings-title").textContent = "LinkedIn account";
    $(".pop-link").href = API + "/export";
    for (const child of [...$(".modal-body").children]) {
      if (child.id !== "account-group" && !child.contains($("#reset")) && !child.classList.contains("activity")) child.hidden = true;
    }
  }
  applyTheme();
  setCollapsed(load("collapsed", false) && innerWidth > 760);
  setupSegmented($("#route-mode"), S.mode, onModeChange);
  renderMain();
  pollStatus().then(boot);
  setInterval(pollStatus, 1000);
  setInterval(() => {
    const c = S.status && S.status.crawl;
    if (c && (c.running || c.inflight.length)) refreshGraph();
  }, 3000);
})();
