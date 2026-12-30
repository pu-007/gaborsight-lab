///|
/// Focus the card-width slider while keeping the calibration card and its
/// left/right edges on screen. In short viewports the browser's default
/// centering scroll can push the card above the fold, so scroll minimally to
/// the union of the card and slider instead. The same scroll helper is also
/// bound to native focus return and after re-render only when the slider
/// still owns focus, so it never steals focus or changes calibration data.
extern "js" fn calibration_scroll_union(focus : Bool) =
  #| focus => {
  #|   const slider = document.getElementById('card-width');
  #|   if (!slider) return;
  #|   const scrollUnion = () => {
  #|     if (document.activeElement !== slider) return;
  #|     const card = document.getElementById('card');
  #|     const margin = 8;
  #|     const vh = window.innerHeight;
  #|     if (!card) {
  #|       slider.scrollIntoView({block: 'nearest', inline: 'nearest'});
  #|       return;
  #|     }
  #|     const c = card.getBoundingClientRect();
  #|     const s = slider.getBoundingClientRect();
  #|     const top = Math.min(c.top, s.top);
  #|     const bottom = Math.max(c.bottom, s.bottom);
  #|     let delta = 0;
  #|     if (bottom - top <= vh - 2 * margin) {
  #|       if (top < margin) delta = top - margin;
  #|       else if (bottom > vh - margin) delta = bottom - (vh - margin);
  #|     } else if (s.bottom > vh - margin) {
  #|       delta = s.bottom - (vh - margin);
  #|     } else if (s.top < margin) {
  #|       delta = s.top - margin;
  #|     }
  #|     if (delta !== 0) window.scrollBy(0, delta);
  #|   };
  #|   window.__gsCalibrationScrollUnion = scrollUnion;
  #|   if (!window.__gsCalibrationUnionBound) {
  #|     window.__gsCalibrationUnionBound = true;
  #|     document.addEventListener('focusin', event => {
  #|       const target = event.target;
  #|       if (!target || target.id !== 'card-width') return;
  #|       const later = () => {
  #|         if (document.activeElement === target) {
  #|           window.__gsCalibrationScrollUnion?.();
  #|         }
  #|       };
  #|       requestAnimationFrame(() => requestAnimationFrame(later));
  #|       setTimeout(later, 0);
  #|     });
  #|   }
  #|   if (focus) {
  #|     slider.focus({preventScroll: true});
  #|     scrollUnion();
  #|   } else if (document.activeElement === slider) {
  #|     requestAnimationFrame(scrollUnion);
  #|   }
  #| }

///|
fn focus_calibration_slider() -> Unit {
  calibration_scroll_union(true)
}

///|
/// Scroll only, and only when the slider still owns focus after native focus
/// scrolling or a calibration re-render. Never moves focus or edits state.
fn keep_calibration_slider_in_view() -> Unit {
  calibration_scroll_union(false)
}

///|
extern "js" fn focus_display_gate() =
  #| () => {
  #|   const gate = document.getElementById('display-gate');
  #|   if (!gate) return;
  #|   gate.focus({preventScroll: true});
  #|   gate.scrollIntoView({block: 'center', inline: 'nearest'});
  #| }

///|
extern "js" fn reveal_calibration_next() =
  #| () => {
  #|   const result = document.getElementById('result');
  #|   const next = ['trial-practice', 'trial-start']
  #|     .map(id => document.getElementById(id))
  #|     .find(el => el && getComputedStyle(el).visibility !== 'hidden' &&
  #|       el.getClientRects().length > 0) || null;
  #|   const elements = [result, next].filter(Boolean);
  #|   if (!elements.length) return;
  #|   const rects = elements.map(el => el.getBoundingClientRect());
  #|   const top = Math.min(...rects.map(r => r.top));
  #|   const bottom = Math.max(...rects.map(r => r.bottom));
  #|   const margin = 12;
  #|   if (top >= margin && bottom <= innerHeight - margin) return;
  #|   if (bottom - top <= innerHeight - 2 * margin) {
  #|     const delta = bottom > innerHeight - margin
  #|       ? bottom - (innerHeight - margin) : top - margin;
  #|     window.scrollBy(0, delta);
  #|   } else if (result) {
  #|     result.scrollIntoView({block: 'nearest', inline: 'nearest'});
  #|   }
  #| }

///|
/// Explicitly leaving fullscreen to inspect results waits for the fullscreen
/// exit and the rendered result/export region before moving focus there.
extern "js" fn focus_history_after_exit() =
  #| () => {
  #|   let tries = 0;
  #|   const attempt = () => {
  #|     tries += 1;
  #|     if (!document.fullscreenElement) {
  #|       const target = document.getElementById('session-result') ||
  #|         document.getElementById('session-export') ||
  #|         document.getElementById('session-history');
  #|       if (target) {
  #|         target.focus({preventScroll: true});
  #|         target.scrollIntoView({block: 'start', inline: 'nearest'});
  #|         return;
  #|       }
  #|     }
  #|     if (tries < 120) setTimeout(attempt, 16);
  #|   };
  #|   requestAnimationFrame(attempt);
  #| }

///|
fn display_buffer_gate(c : Calibration) -> (Int32, Int32)? {
  match c.display {
    Some(d) if d.usable() && (d.pixels_x < 512 || d.pixels_y < 512) =>
      Some((d.pixels_x, d.pixels_y))
    _ => None
  }
}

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
  let buffer_gate : (Int32, Int32)? = if training_page {
    display_buffer_gate(c)
  } else {
    None
  }
  let display_insufficient = buffer_gate is Some(_)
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
          ..match buffer_gate {
            Some((pixel_width, pixel_height)) =>
              [
                @html.div(
                  id="display-gate",
                  class="display-gate",
                  attrs=@html.Attrs::build().role("alert").tabindex(-1),
                  [
                    @html.strong("显示条件不足"),
                    @html.p(
                      "当前绘图缓冲 \{pixel_width}×\{pixel_height}，宽高均需至少 512 像素。请放大视口或降低缩放后重新校准。",
                    ),
                  ],
                ),
              ]
            None => []
          },
          @html.div(
            id="result",
            class=if c.confirmed is Some(_) && !display_insufficient {
              "success"
            } else if display_insufficient && c.confirmed is Some(_) {
              "guidance"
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
