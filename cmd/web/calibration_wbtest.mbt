///|
fn desktop() -> Display {
  {
    width: 1920,
    height: 1080,
    pixels_x: 3840,
    pixels_y: 2160,
    available: 960,
    focused: true,
    conditions: "screen A",
  }
}

///|
test "card width uses the actual horizontal buffer ratio exactly once" {
  let d = desktop()
  for
    (pixels_x, expected) in [
      (3840, 856.0),
      (1920, 428.0),
      (2400, 535.0),
      (2401, 535.2229166666667),
    ] {
    let input = prepare({ ..d, pixels_x, }, 428, "500.5").unwrap()
    assert_eq(input.card_mm, 85.60)
    assert_eq(input.distance_mm, 500.5)
    assert_true((input.card_pixels - expected).abs() < 1.0e-10)
  }
}

///|
test "reject invalid distances, clipped cards and empty surfaces" {
  let d = desktop()
  for text in ["", "0", "-1", "NaN", "Infinity", "1e309", "50 cm", "1_000"] {
    assert_true(prepare(d, 428, text) is None)
  }
  for
    bad in [
      { ..d, width: 0, },
      { ..d, height: 0, },
      { ..d, pixels_x: 0, },
      { ..d, pixels_y: 0, },
      { ..d, available: 427, },
      { ..d, focused: false, },
    ] {
    assert_true(prepare(bad, 428, "500") is None)
  }
  assert_true(prepare(d, 0, "500") is None)
}

///|
test "a stale fullscreen measurement cannot be confirmed or restored" {
  let d = desktop()
  let start = transition(transition(calibration(), Entered), Observed(d))
  let ready = transition(transition(start, Adjust(428)), Distance("500"))
  let ok = transition(ready, Confirm(d, 428))
  assert_true(ok.confirmed is Some(_))
  assert_true(transition(ready, Confirm(d, 427)).confirmed is None)
  for
    changed in [
      { ..d, conditions: "screen B", },
      { ..d, focused: false, },
      { ..d, pixels_x: 1920, },
      { ..d, height: 1000, },
    ] {
    assert_true(transition(ready, Confirm(changed, 428)).confirmed is None)
    let back = transition(transition(ok, Observed(changed)), Observed(d))
    assert_true(back.confirmed is None)
  }
  for event in [Adjust(429), Distance("501"), Restart, Left] {
    assert_true(transition(ok, event).confirmed is None)
  }
  let left = transition(ok, Left)
  assert_true(transition(left, Confirm(d, 428)).confirmed is None)
  assert_eq(transition(left, Entered).distance, "")
}
