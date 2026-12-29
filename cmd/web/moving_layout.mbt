///|
fn moving_science_condition(
  condition : MovingCondition,
) -> @moving_gabor.Condition raise @moving_gabor.MovingGaborError {
  @moving_gabor.Condition::new(
    direction=moving_science_direction(condition.direction),
    shift_deg=condition.shift_deg,
    gap_deg=condition.gap_deg,
    support_radius_deg=condition.support_radius_deg,
    frequency_cpd=condition.frequency_cpd,
    sigma_u_deg=condition.sigma_u_deg,
    sigma_v_deg=condition.sigma_v_deg,
    contrast=condition.contrast,
    phase_deg=condition.phase_deg,
  )
}

///|
fn moving_frame(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> @frame.LocalFrame raise @moving_gabor.MovingGaborError {
  let condition = plan.moving.unwrap()
  let science = moving_science_condition(condition)
  let display = trial_geometry(cal) catch {
    err => raise @moving_gabor.Geometry(err)
  }
  let background = try! @photometry.LinearLight::new(
    condition.background_linear,
  )
  @moving_gabor.generate_local_frame(
    display~,
    canvas_width_px=cal.width_buffer_px,
    canvas_height_px=cal.height_buffer_px,
    condition=science,
    background~,
    mode=Nearest,
  )
}

///|
fn moving_renderer() -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    guard cal.width_buffer_px >= 512 && cal.height_buffer_px >= 512 else {
      return Err(
        minimum_buffer_notice(cal.width_buffer_px, cal.height_buffer_px),
      )
    }
    try {
      let frame = moving_frame(cal, plan)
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
      @moving_gabor.Clipped
      | @moving_gabor.Layout(
        @frame.Placement(cause=@frame.Geometry(OutsideImage), ..),
      ) =>
        Err(
          "刺激会被画布边缘截断，未开始。请复核校准和显示范围。",
        )
      @moving_gabor.Layout(@frame.Placement(cause=@frame.SamplingX(_), ..))
      | @moving_gabor.Layout(@frame.Placement(cause=@frame.SamplingY(_), ..)) =>
        Err(
          "校准条件下刺激采样不足，未开始。请复核校准。",
        )
      @moving_gabor.Layout(@frame.CompositeLight(..)) =>
        Err("刺激叠加超出亮度范围，未开始。")
      @moving_gabor.Layout(@frame.Output(@frame.LocalPixelLimit(..))) =>
        Err("刺激局部帧超过 Science 像素上限，未开始。")
      @moving_gabor.InvalidShift
      | @moving_gabor.InvalidGap
      | @moving_gabor.InvalidSupportRadius
      | @moving_gabor.InvalidFrequency
      | @moving_gabor.InvalidSigmaU
      | @moving_gabor.InvalidSigmaV
      | @moving_gabor.InvalidContrast
      | @moving_gabor.InvalidPhase =>
        Err("移图条件无效，未开始。请重新开始会话。")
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
