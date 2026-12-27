// What the widget knows about the running model, and what follows from it.
// Everything read here comes from other programs: it is checked and cut.

var STANDARD = "http://127.0.0.1:9930"
var STATES = ["off", "loading", "running", "failed", "outside"]
var LARGEST = 200000

// Syncyard only answers on this PC, under these two names.
function address(value) {
  var parts = /^http:\/\/(127\.0\.0\.1|localhost):(\d{1,5})\/?$/.exec(String(value).trim())
  var port = parts ? Number(parts[2]) : 0
  return port > 0 && port < 65536 ? "http://" + parts[1] + ":" + port : STANDARD
}

// One line of plain text, without characters that steer how it is written.
function words(value, most) {
  if (typeof value !== "string") return ""
  var kept = Array.from(value.slice(0, most * 4)).map(function(c) {
    var code = c.codePointAt(0)
    if (code < 32 || code > 126 && code < 160 || code === 0x2028 || code === 0x2029) return " "
    return code === 0x200e || code === 0x200f || code > 0x2029 && code < 0x202f || code > 0x2065 && code < 0x206a ? "" : c
  }).join("").trim()
  return kept.length > most ? kept.slice(0, most - 1) + "\u{2026}" : kept
}

function amount(value, most) {
  return typeof value === "number" && value > 0 && value <= (most || 1e15) ? value : 0
}

function object(text) {
  if (typeof text !== "string" || text.length > LARGEST) return null
  try {
    var data = JSON.parse(text)
    return data && typeof data === "object" && !Array.isArray(data) ? data : null
  } catch (error) {
    return null
  }
}

function nothing() {
  return { backend: false, state: "off", title: "", runtime: "", version: "", context: 0, since: 0, used: 0, total: 0, line: "", port: 0, page: false }
}

function lastLine(log) {
  if (!Array.isArray(log)) return ""
  for (var i = log.length - 1; i >= 0; i--) {
    var line = words(log[i], 300)
    if (line) return line
  }
  return ""
}

// The answer of /api/state, or null when it isn't one.
function readState(text) {
  var data = object(text)
  if (!data || STATES.indexOf(data.state) < 0) return null
  var gpu = data.gpu || {}
  return {
    backend: true,
    state: data.state,
    title: words(data.title, 120) || words(data.model, 120),
    runtime: words(data.runtime, 60),
    version: words(data.version, 60),
    context: amount(data.context),
    since: amount(data.since),
    used: amount(gpu.used),
    total: amount(gpu.total),
    line: data.state === "failed" ? lastLine(data.log) : "",
    port: amount(data.port, 65535),
    page: data.frontend !== false
  }
}

// What look.py found.
function readLook(text) {
  var data = object(text), view = nothing()
  var program = data ? words(data.program, 60) : ""
  if (!program) return view
  var gpu = data.gpu || {}
  view.state = "outside"
  view.title = words(data.model, 120)
  view.runtime = program
  view.port = amount(data.port, 65535)
  view.used = amount(gpu.used)
  view.total = amount(gpu.total)
  return view
}

// Milliseconds until the next look.
function pause(view, opened) {
  if (view.backend) return opened || view.state === "loading" ? 1000 : 5000
  return opened ? 3000 : 10000
}

// Whether the backend counts as gone after this many looks without an answer.
function gone(view, misses) {
  return !view.backend || misses > 1
}

// Syncyard never stops a server that it didn't start, so that has no button.
function buttons(view) {
  if (!view.backend) return []
  var found = view.state === "running" || view.state === "loading" ? ["unload"] : view.state === "failed" ? ["dismiss"] : []
  return view.page ? found.concat("open") : found
}

// Exact is for a load, where the seconds count.
function elapsed(seconds, exact) {
  var s = Math.max(0, Math.floor(seconds))
  if (s < 60) return { key: "seconds", values: [s] }
  if (s < 3600 && exact) return { key: "exact", values: [Math.floor(s / 60), s % 60] }
  if (s < 3600) return { key: "minutes", values: [Math.floor(s / 60)] }
  if (s < 86400) return { key: "hours", values: [Math.floor(s / 3600), Math.floor(s % 3600 / 60)] }
  return { key: "days", values: [Math.floor(s / 86400), Math.floor(s % 86400 / 3600)] }
}

function gigabytes(mib) {
  return Math.round(mib / 102.4) / 10
}

// Why the backend refused, in its own words.
function failure(text) {
  var data = object(text)
  return data ? words(data.error, 300) : ""
}

if (typeof module !== "undefined") {
  module.exports = { address: address, readState: readState, readLook: readLook, nothing: nothing, pause: pause, gone: gone,
    buttons: buttons, elapsed: elapsed, gigabytes: gigabytes, failure: failure }
}
