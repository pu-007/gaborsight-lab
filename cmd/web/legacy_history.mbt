///|
fn legacy_history(storage : TrialStorage) -> @rabbita.Val[@rabbita.Html] {
  let raw = read_trial_checkpoint(storage.key())
  let trial = restore_trial(storage, raw)
  let prefix = "gabor-sight-legacy-" +
    storage.mode.triplet().map(protocol => protocol.id() + "-").unwrap_or("") +
    "session-" +
    storage.slot.name()
  let (state, emit) = @rabbita.create_state((), update=(
    _,
    event : SessionMsg,
    _,
  ) => {
    let action = match event {
      ExportJson =>
        trial.map(trial => {
          (".json", "application/json", session_json(storage.slot, trial))
        })
      ExportCsv =>
        trial.map(trial => {
          (".csv", "text/csv", session_csv(storage.slot, trial))
        })
      ExportOriginal if trial is Some(_) =>
        Some(("-checkpoint.json", "application/json", raw))
      _ => None
    }
    let cmd = match action {
      Some((extension, mime, content)) =>
        @cmd.custom_cmd(_ => {
          download_history(prefix + extension, mime + ";charset=utf-8", content)
        })
      None => @cmd.none
    }
    ((), cmd)
  })
  state.view(_ => {
    @html.main_(
      [
        @html.h1("旧会话 · 会话 " + storage.slot.name()),
        @html.p([
          @html.a(
            href=storage.mode.href(storage.slot),
            escape=true,
            "返回当前构建的会话",
          ),
        ]),
        ..match trial {
          Some(trial) =>
            [
              @html.p(
                id="legacy-notice",
                "此会话使用早期 Science 来源，历史可查阅和导出。续跑需使用原构建。开放尝试在导出视图中记为页面重启，原件保留原状态。",
              ),
              @html.button(
                on_click=emit(ExportOriginal),
                "下载原始检查点",
              ),
              session_history(trial, emit, phase=HistoryReadOnly),
            ]
          None =>
            [
              @html.p(
                id="legacy-notice",
                "未找到通过校验的旧会话记录。该记录未加载，浏览器原件保持原状。",
              ),
            ]
        },
      ],
    )
  })
}
