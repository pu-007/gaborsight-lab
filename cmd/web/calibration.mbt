///|
fn distance_mm(text : String) -> Double? {
  guard !text.contains("_") else { return None }
  let mm = @string.parse_double(text) catch { _ => return None }
  if mm.is_finite() && mm > 0 {
    Some(mm)
  } else {
    None
  }
}

///|
fn prepare(display : Display, card_css : Double, distance : String) -> Inputs? {
  guard display.focused &&
    display.usable() &&
    card_css > 0 &&
    card_css <= display.width &&
    card_css <= display.available.to_double() else {
    return None
  }
  guard distance_mm(distance) is Some(mm) else { return None }
  let card_pixels = card_buffer_width(card_css, display.width, display.pixels_x)
  guard card_pixels.is_finite() && card_pixels > 0 else { return None }
  Some({ card_mm: 85.60, card_pixels, distance_mm: mm, })
}

///|
fn card_buffer_width(
  card_css : Double,
  width_css : Double,
  width_buffer : Int32,
) -> Double {
  card_css * (width_buffer.to_double() / width_css)
}

///|
fn calibration() -> Calibration {
  {
    active: false,
    request: 0,
    pending: false,
    display: None,
    width: 400,
    distance: "",
    confirmed: None,
    notice: "",
  }
}

///|
fn Display::usable(self : Display) -> Bool {
  self.width.is_finite() &&
  self.height.is_finite() &&
  self.width > 0 &&
  self.height > 0 &&
  self.available > 0 &&
  self.pixels_x > 0 &&
  self.pixels_y > 0
}

///|
fn Calibration::can_confirm(self : Calibration) -> Bool {
  self.display is Some(d) &&
  d.usable() &&
  d.focused &&
  distance_mm(self.distance) is Some(_)
}

///|
fn transition(state : Calibration, event : CalibrationMsg) -> Calibration {
  match event {
    Cancel if state.active && !state.pending => transition(state, Left)
    Cancel => transition(state, Request(false))
    // Fullscreen can already be granted while the preview still owns focus.
    Request(false) if state.display is None && (state.pending || state.active) =>
      {
        ..calibration(),
        request: state.request,
        notice: "已取消全屏校准，校准输入已清除。可重新进入全屏校准。",
      }
    Request(enter) => {
      guard !state.pending && state.active != enter else { return state }
      {
        ..state,
        request: state.request + 1,
        pending: true,
        notice: if enter {
          "正在请求全屏，按 Esc 可取消。"
        } else {
          state.notice
        },
      }
    }
    Finished(request, failure) => {
      guard state.pending && state.request == request else { return state }
      if failure is Some(notice) {
        { ..state, pending: false, confirmed: None, notice, }
      } else if state.active {
        transition(state, Left)
      } else {
        { ..calibration(), request, active: true, }
      }
    }
    CleanupExited(request) =>
      if state.active && !state.pending && state.request == request + 1 {
        transition({ ..calibration(), request: state.request, }, Request(true))
      } else {
        state
      }
    CleanupFailed(request) =>
      if !state.active && !state.pending && request == state.request {
        {
          ..state,
          notice: "退出失败，请使用浏览器的退出全屏功能。",
        }
      } else {
        state
      }
    _ if !state.active => state
    Left =>
      {
        ..calibration(),
        request: state.request,
        notice: "已退出全屏，校准输入已清除。可重新进入全屏校准。",
      }
    Observed(display) | BufferChanged(display) => {
      if event is Observed(_) && state.display == Some(display) {
        return state
      }
      let notice = if !display.focused {
        "窗口失去焦点，校准已失效。返回后请重新对齐并输入视距。"
      } else if state.display is Some(previous) {
        if !previous.focused {
          "焦点已恢复，请重新对齐并输入视距。"
        } else {
          "屏幕、尺寸或缩放已变化，校准已失效。请重新对齐并输入视距。"
        }
      } else {
        ""
      }
      {
        ..state,
        display: Some(display),
        width: state.width.clamp(min=1, max=display.available.max(1)),
        distance: "",
        confirmed: None,
        notice,
      }
    }
    Adjust(width) => {
      guard state.display is Some(d) && width > 0 && width <= d.available else {
        return state
      }
      {
        ..state,
        width,
        confirmed: None,
        notice: if state.confirmed is Some(_) {
          "卡宽已更改，请重新确认。"
        } else {
          ""
        },
      }
    }
    Distance(distance) =>
      {
        ..state,
        distance,
        confirmed: None,
        notice: if state.confirmed is Some(_) {
          "视距已更改，请重新确认。"
        } else {
          ""
        },
      }
    Confirm(display, measured) => {
      guard state.display == Some(display) else {
        return transition(state, Observed(display))
      }
      guard state.can_confirm() else { return state }
      guard measured == state.width.to_double() &&
        prepare(display, measured, state.distance) is Some(inputs) else {
        return {
          ..state,
          confirmed: None,
          notice: "请检查视距、窗口焦点及卡片是否完整显示，再次确认。",
        }
      }
      { ..state, confirmed: Some(inputs), notice: "", }
    }
    Restart => {
      let reset = {
        ..calibration(),
        active: true,
        request: state.request,
        pending: state.pending,
      }
      if state.display is Some(d) {
        transition(reset, Observed(d))
      } else {
        reset
      }
    }
  }
}
