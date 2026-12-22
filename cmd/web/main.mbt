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
) -> @rabbita.Val[@rabbita.Html] {
  let initial : Preview = { protocol: Detection, target_first: true, }
  let (state, emit) = @rabbita.create_pure_state(initial, update~)
  let initial = staircase.map(fn(config) {
    { cursor: config.0, streak: config.1, contrast: config.2, }
  })
  let trial = trial_state(plan, staircase?=initial)
  let advance = staircase.map(fn(config) { config.3 })
  let (screen, dispatch) = @rabbita.create_state(
    { calibration: calibration(), epoch: 0, trial, },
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
      return calibration_view(c, adjust, extra?)
    }
    @html.main_([
      @html.header([
        @html.strong("GaborSight Lab"),
        @html.div(class="tools", [
          @html.a(
            href="https://github.com/pu-007/gaborsight-science",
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
      @html.small("协议预览  /  2IFC"),
      @html.h1("哪一段出现了中心目标？"),
      @html.p(
        "切换任务，比较两次呈现的差别。图中用条纹圆点标出刺激位置。",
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
      @html.footer(
        "仅展示任务结构。示意图未经校准，不计时、不记录作答，也不提供医学评估。",
      ),
    ])
  })
}

///|
fn main {
  ignore(persisted_trial_marker())
  @rabbita.new(() => preview()).mount("app")
}
