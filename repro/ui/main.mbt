///|
fn initialize(emit : @cmd.Emit[Msg]) -> (Model, @cmd.Cmd) {
  (
    Loading,
    @cmd.custom_cmd(scheduler => {
      fetch_inputs(
        (reference, version) => scheduler.add(emit(Loaded(reference, version))),
        path => scheduler.add(emit(StartupError(path))),
      )
    }),
  )
}

///|
fn load_panel(raw : String, version : String) -> Model {
  let reference : Reference = @json.from_json(@json.parse(raw)) catch {
    _ => return LoadFailed("native.json")
  }
  // The adapter verifies the preset and byte contract. Cross-check the site stamp.
  let stamp = @json.parse(version) catch {
    _ => return LoadFailed("version.json")
  }
  guard stamp
    is {
      "commit": String(commit),
      "science_version": String(science),
      "science_sha256": String(digest),
      ..
    } &&
    !commit.is_empty() &&
    reference.scienceVersion == science &&
    reference.scienceSha256 == digest else {
    return LoadFailed("version.json")
  }
  guard reference.cases.get(0) is Some(sample) else {
    return LoadFailed("native.json")
  }
  Ready({ reference, commit, sample, selected: JS, generation: 0, results: {}, })
}

///|
fn backend_error(code : String, message : String) -> Outcome {
  // Keep browser exception text (which may contain local URLs) out of reports.
  if code == "UNSUPPORTED" {
    return Unavailable
  }
  if code == "INVALID_OUTPUT" ||
    message.has_prefix("Invalid gray8") ||
    message == "Unexpected frame size" {
    return Failed("灰度字节类型、长度或数值无效")
  }
  if message.contains(" HTTP ") ||
    message.contains("imported module") ||
    message == "Failed to fetch" {
    return Failed("后端文件加载失败，请重新计算或刷新页面")
  }
  Failed("后端初始化或计算失败，请重新计算或刷新页面")
}

///|
fn start(
  panel : Panel,
  sample : Sample,
  emit : @cmd.Emit[Msg],
) -> (Model, @cmd.Cmd) {
  let generation = panel.generation + 1
  let results : Map[Backend, Outcome] = Map([])
  for backend in backends {
    results[backend] = Pending
  }
  let next = { ..panel, sample, generation, results, }
  let cmd = @cmd.custom_cmd(scheduler => {
    for backend in backends {
      fn receive(outcome : Outcome) {
        scheduler.add(emit(Received(generation, backend, outcome)))
      }
      compute_frame(
        backend.key(),
        sample.id,
        (pixels, ms) => receive(measure(sample.pixels, pixels, ms)),
        (code, message) => receive(backend_error(code, message)),
      )
    }
  })
  let draw = @cmd.custom_cmd(kind=AfterRender, _ => {
    let bytes = Bytes::makei(sample.pixels.length(), i => {
      sample.pixels[i].to_byte()
    })
    draw_gray("native", sample.width, sample.height, bytes)
  })
  (Ready(next), @cmd.batch([cmd, draw]))
}

///|
fn draw_selection(panel : Panel) -> @cmd.Cmd {
  guard panel.results[panel.selected] is Measured(m) else { return @cmd.none }
  @cmd.custom_cmd(kind=AfterRender, _ => {
    let { width, height, pixels, .. } = panel.sample
    draw_gray("actual", width, height, m.pixels)
    draw_gray("diff", width, height, difference_image(pixels, m.pixels))
  })
}

///|
fn update(model : Model, msg : Msg, emit : @cmd.Emit[Msg]) -> (Model, @cmd.Cmd) {
  match (model, msg) {
    (Loading, StartupError(path)) => (LoadFailed(path), @cmd.none)
    (Loading, Loaded(raw, version)) => {
      let loaded = load_panel(raw, version)
      guard loaded is Ready(panel) else { return (loaded, @cmd.none) }
      start(panel, panel.sample, emit)
    }
    (Ready(panel), Select(backend)) => {
      let next = { ..panel, selected: backend, }
      (Ready(next), draw_selection(next))
    }
    (Ready(panel), Choose(key, value)) =>
      start(panel, panel.choose(key, value), emit)
    (Ready(panel), Rerun) => start(panel, panel.sample, emit)
    (Ready(panel), Received(generation, backend, outcome)) => {
      guard generation == panel.generation && panel.results[backend] == Pending else {
        return (model, @cmd.none)
      }
      let results = panel.results.copy()
      results[backend] = outcome
      let next = { ..panel, results, }
      (
        Ready(next),
        if panel.selected == backend {
          draw_selection(next)
        } else {
          @cmd.none
        },
      )
    }
    (Ready(panel), Download) => {
      // Recheck the live model even if an old button is still visible before paint.
      guard panel.report() is Some(report) else { return (model, @cmd.none) }
      let name = "gaborsight-repro-\{panel.sample.id}.json"
      (model, @cmd.custom_cmd(_ => save_report(name, report.stringify())))
    }
    _ => (model, @cmd.none)
  }
}

///|
fn main {
  @rabbita.new(() => {
    let (state, emit) = @rabbita.create_state_with_init(
      init=initialize,
      update~,
    )
    state.view(model => view(model, emit))
  }).mount("app")
}
