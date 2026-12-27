const test = require("node:test")
const assert = require("node:assert")
const Model = require("../Model.js")

// As in Syncyard's docs/api.md
const example = {
  state: "running", model: "a", title: "A", version: "First", runtime: "fake", port: 9933, page: "/", since: 1790000000.0,
  older: false, canRestart: false, log: [], context: 2048, frontend: true, gpu: { used: 2048, total: 24576 }, theme: "",
  notice: null, configError: null, canRestore: true, ratings: { checking: 0, of: 0, checked: 1790000000.0, error: "" }, revision: 1790000000123
}
const read = changes => Model.readState(JSON.stringify(Object.assign({}, example, changes)))

test("an address on this PC is taken, anything else is the default", () => {
  const standard = "http://127.0.0.1:9930"
  assert.equal(Model.address("http://localhost:8000/"), "http://localhost:8000")
  assert.equal(Model.address(" http://127.0.0.1:65535 "), "http://127.0.0.1:65535")
  for (const odd of ["https://evil.example", "http://127.0.0.1:0", "http://127.0.0.1:65536", "http://127.0.0.1:9930@evil.example",
    "http://127.0.0.1:9930/x", "http://127.0.0.1", "", 7, null, undefined, {}]) assert.equal(Model.address(odd), standard, String(odd))
})

test("what the backend says is read", () => {
  assert.deepEqual(read({}), { backend: true, state: "running", title: "A", runtime: "fake", version: "First", context: 2048,
    since: 1790000000, used: 2048, total: 24576, line: "", port: 9933, page: true })
})

test("an answer that isn't Syncyard's is no answer", () => {
  for (const text of ["", "<html>", "[]", "null", "{}", "7", '{"state":"exploded"}', '{"state":"constructor"}', undefined])
    assert.equal(Model.readState(text), null, String(text))
  assert.equal(read({ notice: "x".repeat(300000) }), null)
})

test("missing and odd fields are blank", () => {
  assert.deepEqual(Model.readState('{"state":"running"}'), { backend: true, state: "running", title: "", runtime: "", version: "", context: 0,
    since: 0, used: 0, total: 0, line: "", port: 0, page: true })
  const odd = read({ title: 7, model: ["x"], runtime: {}, version: null, context: "many", since: -5, gpu: [1], port: 99999999, log: "no" })
  assert.deepEqual([odd.title, odd.runtime, odd.version, odd.context, odd.since, odd.used, odd.total, odd.port, odd.line], ["", "", "", 0, 0, 0, 0, 0, ""])
})

test("markup stays text, control characters go, and long names are cut", () => {
  const turned = String.fromCharCode(0x202e) // writes what follows from right to left
  const title = read({ title: "<img src=x>\n\t" + turned + "e".repeat(1000) }).title
  assert.ok(title.startsWith("<img src=x>") && title.length === 120 && title.endsWith("\u{2026}"))
  assert.ok(!title.includes(turned) && ![...title].some(c => c.charCodeAt(0) < 32))
  assert.equal(read({ runtime: "r".repeat(1000) }).runtime.length, 60)
})

test("a failed load gives its last line that says something", () => {
  assert.equal(read({ state: "failed", log: ["first", "error: out of memory", "  ", ""] }).line, "error: out of memory")
  assert.equal(read({ state: "failed", log: ["y".repeat(5000)] }).line.length, 300)
  assert.equal(read({ state: "failed", log: [] }).line, "")
  assert.equal(read({ log: ["not failed"] }).line, "")
})

test("the model's name stands in for a title", () => {
  assert.equal(read({ title: "", model: "a" }).title, "a")
  assert.equal(read({ frontend: false }).page, false)
})

test("a server found without the backend", () => {
  const view = Model.readLook('{"program":"llama-server","port":8080,"model":"x<b>","gpu":{"used":10,"total":20}}\n')
  assert.deepEqual([view.backend, view.state, view.runtime, view.port, view.title, view.used, view.total], [false, "outside", "llama-server", 8080, "x<b>", 10, 20])
  assert.equal(Model.readLook('{"program":"llama-server","port":8080,"model":"x","gpu":null}').total, 0)
  for (const text of ['{"program":"","port":0,"model":"","gpu":null}', "", "rubbish", "null", "[]"]) assert.deepEqual(Model.readLook(text), Model.nothing())
  assert.equal(Model.nothing().state, "off")
})

test("it looks often only when someone watches or a model loads", () => {
  const off = read({ state: "off" }), loading = read({ state: "loading" })
  assert.equal(Model.pause(off, true), 1000)
  assert.equal(Model.pause(loading, false), 1000)
  assert.equal(Model.pause(off, false), 5000)
  assert.equal(Model.pause(read({}), false), 5000)
  assert.equal(Model.pause(Model.nothing(), false), 10000)
  assert.equal(Model.pause(Model.nothing(), true), 3000)
})

test("one missed answer doesn't mean the backend is gone", () => {
  assert.equal(Model.gone(read({}), 1), false)
  assert.equal(Model.gone(read({}), 2), true)
  assert.equal(Model.gone(Model.nothing(), 1), true)
})

test("only what Syncyard started can be unloaded", () => {
  const buttons = (state, more) => Model.buttons(read(Object.assign({ state }, more)))
  assert.deepEqual(buttons("running"), ["unload", "open"])
  assert.deepEqual(buttons("loading"), ["unload", "open"])
  assert.deepEqual(buttons("failed"), ["dismiss", "open"])
  assert.deepEqual(buttons("off"), ["open"])
  assert.deepEqual(buttons("outside"), ["open"])
  assert.deepEqual(buttons("running", { frontend: false }), ["unload"])
  assert.deepEqual(Model.buttons(Model.nothing()), [])
  assert.deepEqual(Model.buttons(Model.readLook('{"program":"llama","port":1,"model":"x"}')), [])
})

test("how long", () => {
  assert.deepEqual(Model.elapsed(5.9), { key: "seconds", values: [5] })
  assert.deepEqual(Model.elapsed(90), { key: "minutes", values: [1] })
  assert.deepEqual(Model.elapsed(90, true), { key: "exact", values: [1, 30] })
  assert.deepEqual(Model.elapsed(59, true), { key: "seconds", values: [59] })
  assert.deepEqual(Model.elapsed(7500), { key: "hours", values: [2, 5] })
  assert.deepEqual(Model.elapsed(200000), { key: "days", values: [2, 7] })
  assert.deepEqual(Model.elapsed(-3), { key: "seconds", values: [0] })
})

test("memory in GB with one decimal", () => assert.equal(Model.gigabytes(11469), 11.2))

test("why the backend refused", () => {
  assert.equal(Model.failure('{"error":"Because <b>"}'), "Because <b>")
  for (const text of ["", "rubbish", "null", '{"error":7}']) assert.equal(Model.failure(text), "")
})
