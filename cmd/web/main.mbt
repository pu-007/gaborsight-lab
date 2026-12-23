///|
fn interval(state : Preview, first~ : Bool) -> @rabbita.Html {
  let target = state.target_first == first
  let flank = if state.protocol == Masking { "patch" } else { "" }
  @html.article([
    @html.small(if first { "时段 01" } else { "时段 02" }),
    @html.div(class="field", [
      @html.span(class=flank, ""),
      @html.span(class=if target { "patch" } else { "" }, ""),
      @html.span(class=flank, ""),
    ]),
    @html.strong(state.label(first~)),
  ])
}

///|
fn preview(
  renderer? : TrialRenderer,
  plan~ : TrialPlan = synthetic_plan(target=Second),
  staircase? : (Int64, Int32, Double, StaircaseAdvance),
  saved? : (SessionSlot, String, String, () -> Trial),
  practice? : TrialPlan,
  frequency_cpd? : Double,
) -> @rabbita.Val[@rabbita.Html] {
  let initial : Preview = { protocol: Detection, target_first: true, }
  let demo = frequency_cpd is Some(_)
  let (state, emit) = @rabbita.create_pure_state(initial, update~)
  let initial = staircase.map(fn(config) {
    { cursor: config.0, streak: config.1, contrast: config.2, }
  })
  let storage : TrialStorage? = saved.map(fn(config) {
    { slot: config.0, revision: config.1, algorithm: config.2, frequency_cpd, }
  })
  let (trial, storage_blocked) = match (storage, saved) {
    (Some(storage), Some((_, _, _, fresh))) => {
      let raw = read_trial_checkpoint(storage.key())
      if raw.is_empty() {
        (fresh(), false)
      } else {
        match restore_trial(storage, raw) {
          Some(trial) => (trial, false)
          None => (trial_state(plan), true)
        }
      }
    }
    _ => (trial_state(plan, staircase?=initial), false)
  }
  let advance = staircase.map(fn(config) { config.3 })
  let (screen, dispatch) = @rabbita.create_state(
    {
      calibration: calibration(),
      epoch: 0,
      trial,
      practice: practice.map(fn(plan) { trial_state(plan) }),
      storage,
      storage_blocked,
      storage_notice: if storage_blocked {
        "本地会话记录无法读取或与当前版本不兼容。"
      } else {
        ""
      },
      pending_save: None,
    },
    update=(state, event, emit) => {
      session_update(state, event, emit, renderer, advance)
    },
    subscriptions=session_subscriptions,
  )
  let adjust = dispatch.map(fn(msg) { Calibrate(msg) })
  state.view2(screen, (s, session) => {
    let c = session.calibration
    if c.active {
      let extra = renderer.map(_ => trial_controls(session, dispatch))
      return calibration_view(c, adjust, extra?, demo~)
    }
    @html.main_(
      [
        @html.header([
          @html.strong("GaborSight Lab"),
          @html.div(class="tools", [
            @html.a(
              href="https://github.com/pu-007/gaborsight-science",
              escape=true,
              "Science ↗",
            ),
            @html.button(
              id="enter",
              class="primary",
              on_click=adjust(Request(true)),
              "全屏校准",
            ),
          ]),
        ]),
        @html.div(
          class="notice",
          attrs=@html.Attrs::build().role("status"),
          c.notice,
        ),
        ..if demo {
          []
        } else {
          [@html.small("协议预览  /  2IFC")]
        },
        @html.h1("哪一段出现了中心目标？"),
        ..if demo {
          [
            @html.p(
              "全屏校准后，先做一题练习。等两个时段播放完毕，按 1 或 2 选择出现目标的时段。正式会话的四题供合成演示。",
            ),
          ]
        } else {
          [
            @html.p(
              "切换任务，比较两次呈现的差别。条纹圆点标出刺激位置。示意图未经校准，不计时、不记录作答。",
            ),
            @html.div(class="options", [
              @html.button(
                disabled=s.protocol == Detection,
                on_click=emit(Select(Detection)),
                "单目标检测",
              ),
              @html.button(
                disabled=s.protocol == Masking,
                on_click=emit(Select(Masking)),
                "侧向掩蔽",
              ),
            ]),
            @html.section([interval(s, first=true), interval(s, first=false)]),
            @html.button(on_click=emit(Swap), "交换时段顺序"),
          ]
        },
        ..storage_feedback(session, dispatch),
        ..match session.storage {
          Some(storage) =>
            [
              @html.p(
                id="trial-session",
                if storage.frequency_cpd is Some(cpd) {
                  "单图演示 · 会话 " +
                  storage.slot.name() +
                  " · \{cpd} cpd"
                } else {
                  "恢复预演 · 会话 " + storage.slot.name()
                },
              ),
              @html.div(class="tools", [
                // A new document must read the selected slot and recalibrate.
                @html.a(
                  href=if demo { "?session=a" } else { "?session=a#staircase" },
                  escape=true,
                  "会话 a",
                ),
                @html.a(
                  href=if demo { "?session=b" } else { "?session=b#staircase" },
                  escape=true,
                  "会话 b",
                ),
              ]),
              ..if session.storage_blocked {
                []
              } else {
                [
                  ..if session.pending_save is None && session.trial.can_stop() {
                    [stop_control(dispatch)]
                  } else {
                    []
                  },
                  session_history(session.trial, dispatch),
                ]
              },
            ]
          None => []
        },
        @html.footer("本应用不提供医学评估。"),
      ],
    )
  })
}

///|
fn main {
  @rabbita.new(() => preview()).mount("app")
}
