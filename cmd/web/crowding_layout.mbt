///|
priv suberror CrowdingLayoutError {
  CrowdingSupportClipped
  CrowdingPixelLimit
}

///|
priv struct CrowdingFrames {
  window : TrialWindow
  absent : Bytes
  present : Bytes
  background_gray8 : Int32
}

///|
fn crowding_opening(opening : CrowdingOpening) -> @tumbling_e.Opening {
  match opening {
    Right => @tumbling_e.Right
    Down => @tumbling_e.Down
    Left => @tumbling_e.Left
    Up => @tumbling_e.Up
  }
}

///|
fn crowding_window(
  display : @geometry.Display,
  cal : AttemptCalibration,
  condition : CrowdingCondition,
) -> TrialWindow raise {
  let half_n = (condition.grid_n - 1).to_double() / 2.0
  let extent = half_n * condition.center_spacing_deg +
    condition.letter_size_deg / 2.0
  let radius = display.offset_px(position_deg=extent)
  let half_width = cal.width_buffer_px.to_double() / 2
  let half_height = cal.height_buffer_px.to_double() / 2
  let left = (half_width - radius).floor()
  let right = (half_width + radius).ceil()
  let top = (half_height - radius).floor()
  let bottom = (half_height + radius).ceil()
  guard left >= 0 &&
    top >= 0 &&
    right <= cal.width_buffer_px.to_double() &&
    bottom <= cal.height_buffer_px.to_double() else {
    raise CrowdingSupportClipped
  }
  {
    left_px: left.to_int(),
    top_px: top.to_int(),
    width_px: right.to_int() - left.to_int(),
    height_px: bottom.to_int() - top.to_int(),
  }
}

///|
fn crowding_pixel_mask(
  display : @geometry.Display,
  cal : AttemptCalibration,
  condition : CrowdingCondition,
  opening : @tumbling_e.Opening,
  global_x : Double,
  global_y : Double,
) -> (Bool, Bool) {
  try {
    let half_width = cal.width_buffer_px.to_double() / 2
    let half_height = cal.height_buffer_px.to_double() / 2
    let x_deg = display.position_deg(offset_px=global_x - half_width)
    let y_deg = display.position_deg(offset_px=half_height - global_y)
    let spacing = condition.center_spacing_deg
    let size = condition.letter_size_deg
    let ix = @double.round(x_deg / spacing).to_int()
    let iy = @double.round(y_deg / spacing).to_int()
    let offset = (condition.grid_n - 1) / 2
    let cell_col = ix + offset
    let cell_row = offset - iy
    guard cell_col >= 0 &&
      cell_col < condition.grid_n &&
      cell_row >= 0 &&
      cell_row < condition.grid_n else {
      return (false, false)
    }
    let local_x = x_deg - ix.to_double() * spacing
    let local_y = y_deg - iy.to_double() * spacing
    let half = size / 2.0
    guard local_x.abs() <= half && local_y.abs() <= half else {
      return (false, false)
    }
    let raw_col = ((local_x / size + 0.5) * 5.0).floor().to_int()
    let raw_row = ((0.5 - local_y / size) * 5.0).floor().to_int()
    let col5 = if raw_col < 0 { 0 } else if raw_col > 4 { 4 } else { raw_col }
    let row5 = if raw_row < 0 { 0 } else if raw_row > 4 { 4 } else { raw_row }
    let mask = opening.foreground(row=row5, column=col5) catch { _ => false }
    let is_center = cell_row == offset && cell_col == offset
    (mask, is_center)
  } catch {
    _ => (false, false)
  }
}

///|
fn crowding_frames(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> CrowdingFrames raise {
  let condition = plan.crowding.unwrap()
  let display = trial_geometry(cal)
  let window = crowding_window(display, cal, condition)
  let width = window.width_px
  let height = window.height_px
  let count = width * height
  guard count > 0 && count.to_int64() <= @frame.pixel_limit().to_int64() else {
    raise CrowdingPixelLimit
  }
  let opening = crowding_opening(condition.opening)
  let background = try! @photometry.LinearLight::new(
    condition.background_linear,
  )
  let background_gray = @quantization.gray8(
    try! background.encode(),
    mode=Nearest,
  )
  let foreground_light = try! @photometry.LinearLight::new(
    condition.background_linear *
    (1.0 - condition.contrast) /
    (1.0 + condition.contrast),
  )
  let foreground_gray = @quantization.gray8(
    try! foreground_light.encode(),
    mode=Nearest,
  )
  let mask_at = (index : Int32) => {
    let row = index / width
    let col = index % width
    let gx = window.left_px.to_double() + col.to_double() + 0.5
    let gy = window.top_px.to_double() + row.to_double() + 0.5
    crowding_pixel_mask(display, cal, condition, opening, gx, gy)
  }
  let absent = Bytes::makei(count, index => {
    let (mask, is_center) = mask_at(index)
    if mask && !is_center {
      foreground_gray
    } else {
      background_gray
    }
  })
  let present = Bytes::makei(count, index => {
    let (mask, _) = mask_at(index)
    if mask {
      foreground_gray
    } else {
      background_gray
    }
  })
  { window, absent, present, background_gray8: background_gray.to_int(), }
}

///|
fn crowding_renderer() -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    try {
      let frames = crowding_frames(cal, plan)
      let output = frames.window
      guard single_prepare_pixels(
        frames.absent,
        frames.present,
        frames.background_gray8,
        cal.width_buffer_px,
        cal.height_buffer_px,
        output.left_px,
        output.top_px,
        output.width_px,
        output.height_px,
      ) else {
        return Err("画布缓冲不可用，未开始。")
      }
      target = plan.target
      Ok(None)
    } catch {
      CrowdingSupportClipped =>
        Err(
          "刺激会被画布边缘截断，未开始。请复核校准和显示范围。",
        )
      CrowdingPixelLimit =>
        Err("拥挤阵列超过单帧像素上限，未开始。")
      _ => Err("Science 渲染器无法准备拥挤刺激，未开始。")
    }
  }
  let paint = (interval : Interval?) => {
    let label = match interval {
      Some(First) => "first"
      Some(Second) => "second"
      None => "gap"
    }
    single_paint_pixels(interval == Some(target), label)
  }
  (prepare, paint, single_clear_pixels, _ => ())
}
