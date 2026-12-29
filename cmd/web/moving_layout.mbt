///|
priv struct MovingLayout {
  reference_a : TrialPlacement
  reference_b : TrialPlacement
  shifted : TrialPlacement
  output : TrialWindow
}

///|
fn placed_xy(
  display : @geometry.Display,
  cal : AttemptCalibration,
  x_deg : Double,
  y_deg : Double,
  radius_deg : Double,
) -> TrialPlacement raise {
  let half_width = cal.width_buffer_px.to_double() / 2
  let half_height = cal.height_buffer_px.to_double() / 2
  let left = (half_width + display.offset_px(position_deg=x_deg - radius_deg)).floor()
  let right = (half_width + display.offset_px(position_deg=x_deg + radius_deg)).ceil()
  let top = (half_height - display.offset_px(position_deg=y_deg + radius_deg)).floor()
  let bottom = (half_height - display.offset_px(position_deg=y_deg - radius_deg)).ceil()
  guard left >= 0 &&
    top >= 0 &&
    right <= cal.width_buffer_px.to_double() &&
    bottom <= cal.height_buffer_px.to_double() else {
    raise SupportClipped
  }
  {
    x_deg,
    y_deg,
    support: {
      left_px: left.to_int(),
      top_px: top.to_int(),
      width_px: right.to_int() - left.to_int(),
      height_px: bottom.to_int() - top.to_int(),
    },
  }
}

///|
fn trial_window_union(a : TrialWindow, b : TrialWindow) -> TrialWindow {
  let left = if a.left_px < b.left_px { a.left_px } else { b.left_px }
  let top = if a.top_px < b.top_px { a.top_px } else { b.top_px }
  let ar = a.left_px + a.width_px
  let br = b.left_px + b.width_px
  let right = if ar > br { ar } else { br }
  let ab = a.top_px + a.height_px
  let bb = b.top_px + b.height_px
  let bottom = if ab > bb { ab } else { bb }
  {
    left_px: left,
    top_px: top,
    width_px: right - left,
    height_px: bottom - top,
  }
}

///|
fn moving_layout(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> MovingLayout raise {
  let condition = plan.moving.unwrap()
  let display = trial_geometry(cal)
  let radius = condition.support_radius_deg
  let gap = condition.gap_deg
  let shift = condition.shift_deg
  let (a_x, a_y, b_x, b_y, t_x, t_y) = match condition.direction {
    Left => (0.0, gap, 0.0, -gap, -shift, 0.0)
    Right => (0.0, gap, 0.0, -gap, shift, 0.0)
    Up => (-gap, 0.0, gap, 0.0, 0.0, shift)
    Down => (-gap, 0.0, gap, 0.0, 0.0, -shift)
  }
  let reference_a = placed_xy(display, cal, a_x, a_y, radius)
  let reference_b = placed_xy(display, cal, b_x, b_y, radius)
  let shifted = placed_xy(display, cal, t_x, t_y, radius)
  let output = trial_window_union(
    trial_window_union(reference_a.support, reference_b.support),
    shifted.support,
  )
  { reference_a, reference_b, shifted, output, }
}

///|
fn moving_frames(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> (MovingLayout, @frame.LocalFrame) raise {
  let condition = plan.moving.unwrap()
  let layout = moving_layout(cal, plan)
  let display = trial_geometry(cal)
  let window = layout.output.science()
  let target : @frame.Target = {
    frequency_cpd: condition.frequency_cpd,
    sigma_u_deg: condition.sigma_u_deg,
    sigma_v_deg: condition.sigma_v_deg,
    direction_deg: condition.carrier_direction_deg,
    phase_deg: condition.phase_deg,
    contrast: condition.contrast,
  }
  let targets : ReadOnlyArray[@frame.PlacedTarget] = [
    layout.reference_a.science(target),
    layout.reference_b.science(target),
    layout.shifted.science(target),
  ]
  let background = try! @photometry.LinearLight::new(
    condition.background_linear,
  )
  let frame = @frame.generate_local_layout(
    display~,
    canvas_width_px=cal.width_buffer_px,
    canvas_height_px=cal.height_buffer_px,
    window~,
    targets~,
    background~,
    mode=Nearest,
  )
  (layout, frame)
}

///|
fn moving_renderer() -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    try {
      let (_, frame) = moving_frames(cal, plan)
      let output = frame.window
      let background = @quantization.gray8(frame.background_srgb, mode=Nearest)
      guard single_prepare_pixels(
        b"",
        frame.pixels.gray8,
        background.to_int(),
        frame.canvas_width_px,
        frame.canvas_height_px,
        output.left_px,
        output.top_px,
        output.width_px,
        output.height_px,
      ) else {
        return Err("画布缓冲不可用，未开始。")
      }
      target = First
      Ok(None)
    } catch {
      SupportClipped
      | @frame.Placement(cause=@frame.Geometry(@geometry.OutsideImage), ..) =>
        Err(
          "刺激会被画布边缘截断，未开始。请复核校准和显示范围。",
        )
      @frame.Placement(cause=@frame.SamplingX(_), ..)
      | @frame.Placement(cause=@frame.SamplingY(_), ..) =>
        Err(
          "校准条件下刺激采样不足，未开始。请复核校准。",
        )
      @frame.CompositeLight(..) =>
        Err("刺激叠加超出亮度范围，未开始。")
      @frame.Output(@frame.LocalPixelLimit(..)) =>
        Err("刺激局部帧超过 Science 像素上限，未开始。")
      _ => Err("Science 渲染器无法准备移图刺激，未开始。")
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
