///|
fn crowding_frames(
  cal : AttemptCalibration,
  plan : TrialPlan,
) -> @crowding.ArrayFrames raise @crowding.CrowdingError {
  let condition = plan.crowding.unwrap()
  let science = crowding_science_condition(condition)
  let display = trial_geometry(cal) catch {
    err => raise @crowding.Geometry(err)
  }
  let background = try! @photometry.LinearLight::new(
    condition.background_linear,
  )
  @crowding.generate_frames(
    display~,
    canvas_width_px=cal.width_buffer_px,
    canvas_height_px=cal.height_buffer_px,
    condition=science,
    background~,
  )
}

///|
fn crowding_renderer() -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    guard cal.width_buffer_px >= 512 && cal.height_buffer_px >= 512 else {
      return Err(
        minimum_buffer_notice(cal.width_buffer_px, cal.height_buffer_px),
      )
    }
    try {
      let frames = crowding_frames(cal, plan)
      let output = frames.window
      guard single_prepare_pixels(
        frames.absent,
        frames.present,
        frames.background_gray8.to_int(),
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
      @crowding.Clipped =>
        Err(
          "刺激会被画布边缘截断，未开始。请复核校准和显示范围。",
        )
      @crowding.PixelLimit(..) =>
        Err("拥挤阵列超过单帧像素上限，未开始。")
      @crowding.InvalidLetterSize
      | @crowding.InvalidGapRatio
      | @crowding.InvalidGridSize
      | @crowding.InvalidContrast =>
        Err("拥挤条件无效，未开始。请重新开始会话。")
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
