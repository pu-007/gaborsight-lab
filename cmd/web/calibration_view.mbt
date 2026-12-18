///|
fn calibration_view(
  c : Calibration,
  emit : @cmd.Emit[CalibrationMsg],
) -> @rabbita.Html {
  let limit = if c.display is Some(d) { d.available.max(1) } else { c.width }
  let valid = distance_mm(c.distance) is Some(_)
  let invalid = !valid && c.distance != ""
  let usable = c.display is Some(d) &&
    d.width > 0 &&
    d.height > 0 &&
    d.available > 0 &&
    d.pixels_x > 0 &&
    d.pixels_y > 0
  let status = if !usable {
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
  let exit = fullscreen(false, emit)
  let keys = @html.Attrs::build().on_keydown(event => {
    if event.key() == "Escape" && !event.is_composing() && !event.repeat() {
      exit
    } else {
      @cmd.none
    }
  })
  @html.main_(class="calibration", attrs=keys, [
    @html.canvas(
      id="surface",
      attrs=@html.Attrs::build().aria_hidden("true"),
      "",
    ),
    @html.header([
      @html.strong("GaborSight Lab"),
      @html.button(id="exit", on_click=exit, "退出全屏"),
    ]),
    @html.div(class="workspace", [
      @html.div(class="stage", [
        @html.small("01　/　卡片对齐"),
        @html.h1("对齐卡片的左右边缘"),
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
      @html.div(class="panel", [
        @html.small("全屏校准"),
        @html.h2("设置观看条件"),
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
          attrs=@html.Attrs::build().aria_describedby("keys"),
          on_input=emit.map(value => {
            Adjust(@string.parse_int(value) catch { _ => c.width })
          }),
        ),
        @html.p(
          id="keys",
          "拖动滑块，或按 ← → 每次微调 1 像素。",
        ),
        @html.label(for_="distance", [@html.strong("02　观看距离（mm）")]),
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
          class=if invalid { "warning" } else { "" },
          if invalid {
            "只填大于零的毫米数字，例如 500。"
          } else {
            "测量眼睛到屏幕的距离，保持坐姿不变。"
          },
        ),
        @html.button(
          id="confirm",
          class="primary",
          disabled=!valid ||
            !usable ||
            !(c.display is Some({ focused: true, .. })),
          on_click=@cmd.custom_cmd(scheduler => {
            sample_display(scheduler, emit, confirm=true)
          }),
          "确认校准输入",
        ),
        @html.button(id="restart", on_click=emit(Restart), "重新校准"),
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
      ]),
    ]),
    @html.footer(
      "仅准备本次全屏的校准输入，正式训练尚未开放。换屏、调整缩放或移动座位后请重新校准。",
    ),
  ])
}
