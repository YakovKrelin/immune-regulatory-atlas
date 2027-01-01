const fs = require("fs"), vm = require("vm");
const html = fs.readFileSync(process.argv[2], "utf8");
const code = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).join("\n;\n");
const noop = () => {};
const mk = (id = "") => {
  const state = { id, value: "", textContent: "", innerHTML: "", title: "", className: "", selectedIndex: 0, options: [], dataset: {}, style: {} };
  const fn = function () { return proxy; };
  const proxy = new Proxy(fn, {
    get(t, prop) {
      if (prop === "classList") return { add: noop, remove: noop, toggle: noop, contains: () => false };
      if (prop === "style" || prop === "dataset") return state[prop];
      if (prop === "children" || prop === "childNodes" || prop === "options") return state.options;
      if (prop === "querySelectorAll" || prop === "getElementsByTagName" || prop === "getElementsByClassName") return () => [];
      if (prop === "closest" || prop === "querySelector" || prop === "getAttribute") return () => null;
      if (prop === "addEventListener" || prop === "removeEventListener" || prop === "setAttribute" || prop === "insertAdjacentHTML" || prop === "focus" || prop === "blur") return noop;
      if (prop === "appendChild" || prop === "removeChild" || prop === "cloneNode") return c => c || proxy;
      if (prop === "forEach" || prop === "map" || prop === "filter" || prop === "some" || prop === "every") return () => [];
      if (prop in state) return state[prop];
      return proxy;
    },
    set(t, prop, val) { state[prop] = val; return true; },
    apply() { return proxy; }
  });
  return proxy;
};
const cache = new Map();
const getEl = id => { if (!cache.has(id)) cache.set(id, mk(id)); return cache.get(id); };
const doc = mk("#document");
doc.body = mk("body"); doc.documentElement = mk("html"); doc.head = mk("head"); doc.readyState = "complete";
doc.getElementById = getEl;
doc.querySelector = sel => (typeof sel === "string" && sel.startsWith("#")) ? getEl(sel.slice(1)) : mk(sel);
const win = mk("window");
const storage = () => ({ getItem: () => null, setItem: noop, removeItem: noop, clear: noop });
const sb = { console: { log: noop, warn: noop, error: noop }, window: win, document: doc, navigator: { userAgent: "audit" }, localStorage: storage(), sessionStorage: storage(), HTMLElement: function(){}, Element: function(){}, SVGElement: function(){}, Node: { ELEMENT_NODE: 1, TEXT_NODE: 3 }, addEventListener: noop, removeEventListener: noop, setTimeout: () => 0, clearTimeout: noop, setInterval: () => 0, clearInterval: noop, fetch: async () => ({ ok: false, json: async () => [] }) };
win.window = win; win.document = doc; win.localStorage = sb.localStorage; win.sessionStorage = sb.sessionStorage; win.addEventListener = noop; win.removeEventListener = noop; win.setTimeout = () => 0; win.location = { protocol: "http:", href: "http://localhost:8000/" }; win.matchMedia = () => ({ matches: false, addListener: noop, removeListener: noop }); win.getComputedStyle = () => ({});
sb.globalThis = sb;
vm.runInNewContext(code + "\nglobalThis.__CORE__ = (typeof IRA_KNOWLEDGE_CORE !== \"undefined\") ? IRA_KNOWLEDGE_CORE : (window.IRA_KNOWLEDGE_CORE || {});", sb, { timeout: 5000 });
const core = sb.__CORE__ || {};
const loadArr = p => { try { const j = JSON.parse(fs.readFileSync(p, "utf8")); return Array.isArray(j) ? j : []; } catch { return []; } };
const merged = loadArr(process.argv[3]); const xref = loadArr(process.argv[4]);
const slots = [["P1",["p1-ifng-stat1","ifng-stat1"]],["P2",["p2-tlr4-lps","tlr4-lps"]],["P3",["p3-il6-stat3"]],["P4",["p4-tnf-nfkb"]],["P5",["p5-tgfb-smad"]],["P6",["p6-il10-stat3"]],["P7",["p7-type1-ifn"]],["P8",["p8-nlrp3-il1b"]],["S1",["s1-secondary"]],["S2",["s2-secondary"]],["S3",["s3-secondary"]],["S4",["s4-secondary"]],["S5",["s5-secondary"]],["S6",["s6-secondary"]],["S7",["s7-secondary"]],["S8",["s8-secondary"]]];
const valid = new Set(["NOT_EVALUATED","HYPOTHETICAL","MECHANISTICALLY_SUPPORTED","ESTABLISHED_KNOWLEDGE","REFUTED"]);
const findings = [], summaryRows = [];
for (const [slot, aliases] of slots) {
  const key = aliases.find(k => Object.prototype.hasOwnProperty.call(core, k));
  const mRows = merged.filter(r => r && aliases.includes(String(r.axis || "").toLowerCase()));
  const xRows = xref.filter(r => r && aliases.includes(String(r.axis || "").toLowerCase()));
  const dois = Math.max(mRows.length, xRows.length);
  const retracted = mRows.some(r => r && r.blockedByRetraction);
  if (!key) { findings.push(slot + ": MISSING"); summaryRows.push({ slot, key: "<MISSING>", status: "MISSING", complete: "NO", dois, retracted: retracted ? "YES" : "NO" }); continue; }
  const rec = core[key] || {}, l = rec.learning || {}, r = rec.research || {};
  const status = String(r.claimStatus || "MISSING").toUpperCase();
  const missing = [];
  if (!rec.conceptId) missing.push("conceptId");
  if (!Array.isArray(rec.objectTypes) || !rec.objectTypes.length) missing.push("objectTypes");
  if (!l.title || !l.summary) missing.push("learning");
  if (!r.claim || !r.falsification) missing.push("research");
  if (!Array.isArray(r.gates) || r.gates.length < 4) missing.push("gates");
  if (!Array.isArray(rec.relationshipTypes) || !rec.relationshipTypes.length) missing.push("relationshipTypes");
  if (missing.length) findings.push(slot + " (" + key + "): " + missing.join(","));
  if (!valid.has(status)) findings.push(slot + " (" + key + "): invalid status " + status);
  if (retracted && status !== "REFUTED") findings.push(slot + " (" + key + "): retracted but status is " + status);
  summaryRows.push({ slot, key, status, complete: missing.length ? "NO" : "YES", dois, retracted: retracted ? "YES" : "NO" });
}
console.log(JSON.stringify({ totalKeysInCore: Object.keys(core).length, findingsCount: findings.length, findings, summaryRows }));
