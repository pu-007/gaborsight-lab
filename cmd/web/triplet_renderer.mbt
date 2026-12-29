///|
fn TrialWindow::science(self : TrialWindow) -> @frame.Window {
  {
    left_px: self.left_px,
    top_px: self.top_px,
    width_px: self.width_px,
    height_px: self.height_px,
  }
}

///|
fn TripletCondition::target(
  self : TripletCondition,
  contrast : Double,
) -> @frame.Target {
  {
    frequency_cpd: self.frequency_cpd,
    sigma_u_deg: self.sigma_u_deg,
    sigma_v_deg: self.sigma_v_deg,
    direction_deg: self.direction_deg,
    phase_deg: self.phase_deg,
    contrast,
  }
}

///|
fn TrialPlacement::science(
  self : TrialPlacement,
  target : @frame.Target,
) -> @frame.PlacedTarget {
  {
    x_deg: self.x_deg,
    y_deg: self.y_deg,
    window: self.support.science(),
    target,
  }
}

///|
fn triplet_frames(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> (TripletLayout, @frame.LocalFrame, @frame.LocalFrame) raise {
  let condition = plan.triplet.unwrap()
  let layout = triplet_layout(cal, condition)
  let display = trial_geometry(cal)
  let window = layout.output.science()
  let background = @photometry.LinearLight::new(condition.background_linear)
  let center = layout.center.science(condition.target(plan.contrast))
  let (absent, present) : (
    ReadOnlyArray[@frame.PlacedTarget],
    ReadOnlyArray[@frame.PlacedTarget],
  ) = match (layout.left, layout.right, condition.flank_contrast) {
    (Some(left), Some(right), Some(contrast)) => {
      let flank = condition.target(contrast)
      let left = left.science(flank)
      let right = right.science(flank)
      ([left, right], [left, right, center])
    }
    _ => ([], [center])
  }
  let render = targets => {
    @frame.generate_local_layout(
      display~,
      canvas_width_px=cal.width_buffer_px,
      canvas_height_px=cal.height_buffer_px,
      window~,
      targets~,
      background~,
      mode=Nearest,
    )
  }
  (layout, render(absent), render(present))
}

///|
fn triplet_renderer() -> TrialRenderer? {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    guard cal.width_buffer_px >= 512 && cal.height_buffer_px >= 512 else {
      return Err(
        minimum_buffer_notice(cal.width_buffer_px, cal.height_buffer_px),
      )
    }
    try {
      let (layout, absent, present) = triplet_frames(cal, plan)
      let output = present.window
      let background = @quantization.gray8(
        present.background_srgb,
        mode=Nearest,
      )
      guard single_prepare_pixels(
        absent.pixels.gray8,
        present.pixels.gray8,
        background.to_int(),
        present.canvas_width_px,
        present.canvas_height_px,
        output.left_px,
        output.top_px,
        output.width_px,
        output.height_px,
      ) else {
        return Err("画布缓冲不可用，未开始。")
      }
      target = plan.target
      Ok(Some(layout))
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
      _ => Err("Science 渲染器无法准备两段刺激，未开始。")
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
  Some((prepare, paint, single_clear_pixels, _ => ()))
}
