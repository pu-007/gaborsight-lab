///|
test "4K triplet local frames preserve both wings and reject clipped supports" {
  let cal : AttemptCalibration = {
    card_mm: 85.6,
    card_buffer_px: 802,
    distance_mm: 500,
    width_css_px: 1920,
    height_css_px: 1080,
    width_buffer_px: 3840,
    height_buffer_px: 2160,
  }
  let state : StaircaseState = {
    cursor: 2147483646L,
    streak: 0,
    contrast: 0.4,
    spacing_lambda: None,
    session: None,
  }
  let plan = triplet_plan(CenterContrast, 1, state)
  let (layout, absent, present) = triplet_frames(cal, plan)
  assert_eq(present.canvas_width_px, 3840)
  assert_eq(present.canvas_height_px, 2160)
  assert_eq(
    layout.output.width_px * layout.output.height_px,
    present.pixels.gray8.length(),
  )
  assert_true(present.pixels.gray8.length() < 512 * 512)
  assert_eq(absent.pixels.gray8[0], 188)
  assert_true(absent.pixels.gray8 != present.pixels.gray8)
  let left = layout.left.unwrap().support
  let center = layout.center.support
  let row = layout.output.height_px / 2 * layout.output.width_px
  let mut wing_pixels = 0
  for x in left.left_px..<center.left_px {
    let i = row + x - layout.output.left_px
    assert_eq(absent.pixels.gray8[i], present.pixels.gray8[i])
    if absent.pixels.gray8[i] != 188 {
      wing_pixels += 1
    }
  }
  assert_true(wing_pixels > 0)
  let (_, same_wings, stronger) = triplet_frames(cal, { ..plan, contrast: 0.6, })
  assert_true(same_wings.pixels.gray8 == absent.pixels.gray8)
  assert_true(stronger.pixels.gray8 != present.pixels.gray8)
  let (_, blank, single) = triplet_frames(
    cal,
    triplet_plan(UnflankedControl, 1, state),
  )
  assert_true(blank.pixels.gray8.iter().all(code => code == 188))
  assert_true(single.pixels.gray8 != blank.pixels.gray8)
  assert_true(
    (Ok(triplet_frames({ ..cal, distance_mm: 20000, }, plan)) catch {
      SupportClipped => Err(true)
      _ => Err(false)
    })
    is Err(true),
  )
}
