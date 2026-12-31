///|
test "gray8 frame extent, background and invalidation" {
  for preset in 0..<12 {
    assert_eq(@repro.render(preset), 96 * 96)
    assert_eq(@repro.pixel(-1), -1)
    assert_eq(@repro.pixel(0), 188)
    assert_eq(@repro.pixel(96 * 96), -1)
    for i in 0..<(96 * 96) {
      let gray = @repro.pixel(i)
      assert_true(gray >= 0 && gray <= 255)
    }
  }
  for invalid in [-1, 12] {
    assert_eq(@repro.render(invalid), 0)
    assert_eq(@repro.pixel(0), -1)
  }
}

///|
test "direction is the frequency vector, contrast and frequency vary independently" {
  // At 2 cpd and 32 px/degree, a 7.5-pixel offset is near the dark
  // half-cycle. At 4 cpd the same point is near a bright full cycle.
  let center = 47 * 96 + 47
  let right = 47 * 96 + 55
  let down = 55 * 96 + 47
  ignore(@repro.render(0))
  let peak = @repro.pixel(center)
  assert_true(@repro.pixel(right) < 188 && @repro.pixel(down) > 188)
  ignore(@repro.render(1))
  assert_true(@repro.pixel(center) > peak)
  ignore(@repro.render(2))
  assert_true(@repro.pixel(right) > 188)
  ignore(@repro.render(4))
  // At 45 degrees the down-right diagonal is along the stripes.
  assert_true(@repro.pixel(51 * 96 + 51) > 188)
  assert_true(@repro.pixel(51 * 96 + 44) < 188)
  ignore(@repro.render(8))
  assert_true(@repro.pixel(right) > 188 && @repro.pixel(down) < 188)
}
