///|
fn calibration_view(
  c : Calibration,
  emit : @cmd.Emit[CalibrationMsg],
  extra? : @rabbita.Html,
  training_page~ : Bool = false,
  clear_ready~ : Bool = false,
  attrs~ : @html.Attrs = @html.Attrs::build(),
) -> @rabbita.Html {
  let limit = if c.display is Some(d) { d.available.max(1) } else { c.width }
  let invalid = c.distance != "" && distance_mm(c.distance) is None
  let usable = c.display is Some(d) && d.usable()
  let status = if c.display is None {
    "正在检查绘图区域。"
  } else if !usable {
    "绘图区域不可用，请调整窗口大小或退出后重试。"
  } else if c.confirmed is Some(inputs) {
    let pixels = @double.round(inputs.card_pixels * 1000) / 1000
    "输入已确认 · \{inputs.card_mm} mm 对应 \{pixels} 缓冲像素，视距 \{inputs.distance_mm} mm。"
  } else if c.notice == "" {
    "仅本次全屏有效。确认前请检查卡片两端已对齐，视距单位为毫米。"
  } else {
    c.notice
  }
  let resolution = if c.display is Some(d) {
    "\{d.width} × \{d.height} CSS px　/　\{d.pixels_x} × \{d.pixels_y} 缓冲像素"
  } else {
    ""
  }
  @html.main_(class="calibration", attrs~, [
    @html.canvas(
      id="surface",
      attrs=@html.Attrs::build().aria_hidden("true"),
      "",
    ),
    @html.header([
      @html.strong("GaborSight Lab"),
      @html.button(
        id="exit",
        class="secondary",
        on_click=emit(Request(false)),
        "退出全屏",
      ),
    ]),
    @html.div(class="workspace", [
      @html.div(class="stage", [
        @html.small(class="cal-step", "01　/　卡片对齐"),
        @html.h1(
          id="calibration-heading",
          attrs=@html.Attrs::build()
            .tabindex(-1)
            .on_keydown(event => {
              if event.key() == "Enter" &&
                !event.repeat() &&
                !event.is_composing() {
                emit(Request(true))
              } else {
                @cmd.none
              }
            }),
          "对齐卡片的左右边缘",
        ),
        @html.p("将标准卡横放在屏幕前，调节轮廓宽度。"),
        @html.div(id="ruler", [
          @html.div(
            id="card",
            attrs=@html.Attrs::build().style("width", "\{c.width}px"),
            "",
          ),
          @html.strong("85.60 mm"),
        ]),
        @html.div(class="resolution", resolution),
      ]),
      @html.div(
        class="panel",
        [
          @html.small(class="cal-step", "全屏校准"),
          @html.h2("设置观看条件"),
          @html.div(class="cal-field", [
            @html.label(for_="card-width", [
              @html.strong("01　卡片宽度"),
              @html.span("\{c.width} CSS px"),
            ]),
            @html.input(
              id="card-width",
              input_type=Range,
              min=1,
              max=limit,
              step=1,
              value=c.width.to_string(),
              attrs=@html.Attrs::build()
                .aria_describedby("keys")
                .on_keydown(event => {
                  if event.key() == "Enter" &&
                    !event.repeat() &&
                    !event.is_composing() {
                    emit(Request(true))
                  } else {
                    @cmd.none
                  }
                }),
              on_input=emit.map(value => {
                Adjust(@string.parse_int(value) catch { _ => c.width })
              }),
            ),
            @html.p(
              id="keys",
              class="cal-help",
              "拖动滑块，或按 ← → 每次微调 1 像素。",
            ),
          ]),
          @html.div(class="cal-field", [
            @html.label(for_="distance", [
              @html.strong("02　观看距离（mm）"),
            ]),
            @html.input(
              id="distance",
              inputmode="decimal",
              auto_complete="off",
              value=c.distance,
              placeholder="例如 500",
              required=true,
              attrs=@html.Attrs::build()
                .aria_describedby("hint")
                .aria_invalid(invalid.to_string()),
              on_input=emit.map(value => Distance(value)),
            ),
            @html.p(
              id="hint",
              class=if invalid { "warning cal-help" } else { "cal-help" },
              if invalid {
                "只填大于零的毫米数字，例如 500。"
              } else {
                "测量眼睛到屏幕的距离，保持坐姿不变。"
              },
            ),
          ]),
          @html.div(class="cal-actions", [
            @html.button(
              id="confirm",
              class=if c.confirmed is Some(_) { "secondary" } else { "primary" },
              // Keep a stable Tab stop while the latest input awaits DOM patching.
              // Confirm validates the current model again, including keyboard clicks.
              attrs=@html.Attrs::build().aria_disabled(
                (!c.can_confirm()).to_string(),
              ),
              on_click=@cmd.custom_cmd(kind=AfterRender, scheduler => {
                sample_display(scheduler, emit, confirm=true)
              }),
              "确认校准输入",
            ),
            @html.button(
              id="restart",
              class="secondary",
              on_click=emit(Restart),
              "重新校准",
            ),
          ]),
          @html.div(
            id="result",
            class=if c.confirmed is Some(_) {
              "success"
            } else if usable && c.notice == "" {
              "guidance"
            } else {
              "notice"
            },
            attrs=@html.Attrs::build().role("status"),
            status,
          ),
          ..match extra {
            Some(view) => [view]
            None => []
          },
        ],
      ),
    ]),
    @html.footer(
      if clear_ready {
        "本次全屏校准后可进行清晰图像演示。换屏、调整缩放或移动座位后请重新校准。"
      } else if training_page {
        "本次全屏校准后可开始训练。换屏、调整缩放或移动座位后请重新校准。"
      } else {
        "预览校准只在本次全屏有效。换屏、调整缩放或移动座位后请重新校准。"
      },
    ),
  ])
}
