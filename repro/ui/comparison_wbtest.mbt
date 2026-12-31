///|
test "a download needs the exact commit and complete manifest from this build" {
  let revision = "a".repeat(40)
  let digest = "b".repeat(64)
  let assets : Map[String, Json] = Map([])
  for
    file in [
      "index.html", "app.js", "engine.js", "repro.css", "native.json", "gabor.js",
      "gabor.wasm", "gabor-gc.wasm",
    ] {
    assets["repro/" + file] = Json::string(digest)
  }
  let expected = Json::object(assets).stringify()
  assert_true(matches_build(revision, assets, revision, expected, false))
  assert_true(matches_build("local", assets, "local", expected, true))
  assert_false(matches_build("local", assets, "local", expected, false))
  assert_false(matches_build(" ", assets, " ", expected, true))
  assert_false(matches_build(revision, assets, "c".repeat(40), expected, false))
  assets["repro/app.js"] = Json::string("d".repeat(64))
  assert_false(matches_build(revision, assets, revision, expected, false))
  assets.remove("repro/app.js")
  assert_false(matches_build(revision, assets, revision, expected, false))
  assert_false(
    matches_build(
      revision,
      assets,
      revision,
      Json::object(assets).stringify(),
      false,
    ),
  )
}

///|
test "sparse errors use raw gray8 for statistics and saturate only in the image" {
  let expected = [1, 4, 7, 8, 9]
  let actual = b"\x00\x00\x00\x00\x00"
  guard measure(expected, actual, 0.25) is Measured(m) else {
    fail("frame rejected")
  }
  assert_eq(m.different, 5)
  assert_eq(m.max_error, 9)
  assert_eq(m.rmse, (211.0 / 5).sqrt())
  assert_eq(difference_image(expected, actual), b"\x20\x80\xe0\xff\xff")
  assert_true(measure([1], actual, 0) is Failed(_))
  assert_true(measure(expected, actual, -1) is Failed(_))
}

///|
test "a superseded backend cannot unlock a pending report, terminal failures remain exportable" {
  let sample : Sample = {
    id: "test",
    width: 1,
    height: 1,
    pixels: [127],
    params: {
      frequencyCpd: 2,
      orientationDeg: 0,
      contrast: 0.4,
      phaseDeg: 0,
      ppd: 32,
    },
  }
  let reference : Reference = {
    schema: 1,
    scienceVersion: "test",
    scienceSha256: "test",
    command: "test",
    cases: [sample],
  }
  let results : Map[Backend, Outcome] = Map([
    (JS, measure([127], b"\x7f", 1)),
    (Wasm, Unavailable),
    (WasmGC, Pending),
  ])
  let panel : Panel = {
    reference,
    commit: "test",
    sample,
    selected: JS,
    generation: 3,
    results,
  }
  let emit = @cmd.Emit(fn(_ : Msg) { @cmd.none })
  let (previous, _) = update(
    Ready(panel),
    Received(2, WasmGC, Failed("stale")),
    emit,
  )
  assert_true(previous == Ready(panel))
  assert_true(panel.report() is None)
  let (done, _) = update(previous, Received(3, WasmGC, Failed("load")), emit)
  guard done is Ready(latest) else { fail("lost panel") }
  assert_true(
    latest.report()
    is Some(
      {
        "labCommit": "test",
        "results": {
          "wasm": { "status": "unsupported", .. },
          "wasm-gc": { "status": "error", "reason": "load", .. },
          ..
        },
        ..
      },
    ),
  )
  let (retry, _) = update(done, Rerun, emit)
  guard retry is Ready(next) else { fail("lost retry") }
  assert_true(next.generation == 4 && next.report() is None)
  assert_true(latest.complete())
}
