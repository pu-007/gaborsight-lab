///|
test "published Science renders the four 4K center samples in one patch.window" {
  let display = @geometry.Display::new(
    reference_mm=85.6,
    reference_px=802,
    distance_mm=500,
  )
  let target : @frame.Target = {
    frequency_cpd: 4,
    sigma_u_deg: 0.25,
    sigma_v_deg: 0.5,
    direction_deg: 0,
    phase_deg: 0,
    contrast: 0.4,
  }
  let window : @frame.Window = {
    left_px: 1919,
    top_px: 1079,
    width_px: 2,
    height_px: 2,
  }
  let background = @photometry.LinearLight::new(0.5)
  let patch = @frame.generate_local_stimulus(
    display~,
    canvas_width_px=3840,
    canvas_height_px=2160,
    window~,
    target~,
    background~,
    mode=Nearest,
  )
  assert_eq(patch.canvas_width_px, 3840)
  assert_eq(patch.canvas_height_px, 2160)
  assert_eq(patch.window.left_px, 1919)
  assert_eq(patch.window.top_px, 1079)
  assert_eq(patch.pixels.gray8, b"\xDA\xDA\xDA\xDA")
  assert_eq(
    @quantization.gray8(patch.background_srgb, mode=Nearest).to_int(),
    188,
  )
  let oversize = try {
    ignore(
      @frame.generate_local_stimulus(
        display~,
        canvas_width_px=3840,
        canvas_height_px=2160,
        window={ left_px: 0, top_px: 0, width_px: 2160, height_px: 2160, },
        target~,
        background~,
        mode=Nearest,
      ),
    )
    false
  } catch {
    @frame.LocalPixelLimit(requested_pixels=4665600L, limit_pixels=4194304) =>
      true
    _ => false
  }
  assert_true(oversize)
  let undersampled = try {
    ignore(
      @frame.generate_local_stimulus(
        display~,
        canvas_width_px=3840,
        canvas_height_px=2160,
        window~,
        target={ ..target, frequency_cpd: 100, },
        background~,
        mode=Nearest,
      ),
    )
    false
  } catch {
    @frame.Render(@frame.SamplingX(_)) => true
    _ => false
  }
  assert_true(undersampled)
}
