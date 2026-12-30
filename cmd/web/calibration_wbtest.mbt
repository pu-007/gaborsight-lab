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
fn entered(state : Calibration) -> Calibration {
  let waiting = transition(state, Request(true))
  transition(waiting, Finished(waiting.request, None))
}

///|
test "retry during focus handoff needs its own grant before confirmation" {
  let display = desktop()
  let active = transition(entered(calibration()), Observed(display))
  let ready = transition(active, Distance("500"))
  let confirmed = transition(ready, Confirm(display, 400))
  assert_true(confirmed.confirmed is Some(_))
  assert_true(transition(confirmed, Request(true)) == confirmed)
  for previous in [active, confirmed] {
    let cancelled = transition(previous, Cancel)
    assert_true(!cancelled.active && !cancelled.pending)
    assert_true(cancelled.confirmed is None && cancelled.distance == "")
    let retry = transition(cancelled, Request(true))
    assert_true(
      retry.pending && !retry.active && retry.request > previous.request,
    )
    for
      event in [
        Request(true),
        Left,
        Observed(display),
        Distance("500"),
        Confirm(display, 400),
        Finished(previous.request, None),
        CleanupFailed(previous.request),
      ] {
      assert_true(transition(retry, event) == retry)
    }
    let denied = transition(retry, Finished(retry.request, Some("denied")))
    assert_true(!denied.pending && !denied.active && denied.confirmed is None)
    assert_true(entered(denied).active)
    let granted = transition(retry, Finished(retry.request, None))
    assert_true(granted.active && !granted.pending && granted.distance == "")
  }
}

///|
test "a completed old exit can interrupt only the adjacent granted retry" {
  let first = entered(calibration())
  let cleanup = CleanupExited(first.request)
  let idle = transition(first, Cancel)
  let retry = transition(idle, Request(true))
  let active = transition(retry, Finished(retry.request, None))
  let ready = transition(
    transition(active, Observed(desktop())),
    Distance("500"),
  )
  let confirmed = transition(ready, Confirm(desktop(), 400))
  assert_true(confirmed.confirmed is Some(_))
  let restoring = transition(confirmed, cleanup)
  assert_true(restoring.request == active.request + 1)
  assert_true(restoring.pending && !restoring.active)
  assert_true(restoring.distance == "" && restoring.confirmed is None)
  let restored = transition(restoring, Finished(restoring.request, None))
  assert_true(restored.active && !restored.pending)
  for
    state in [
      idle,
      retry,
      transition(active, Cancel),
      transition(active, Request(false)),
      restoring,
      restored,
      transition(restoring, Cancel),
    ] {
    assert_true(transition(state, cleanup) == state)
  }
}

///|
test "escape cancels entry before the first frame and permits immediate retry" {
  let waiting = transition(calibration(), Request(true))
  let cancelled = transition(waiting, Cancel)
  assert_true(!cancelled.pending && !cancelled.active)
  assert_true(cancelled.confirmed is None && cancelled.distance == "")
  let retry = transition(cancelled, Request(true))
  assert_true(retry.pending && retry.request != waiting.request)
  let active = transition(retry, Finished(retry.request, None))
  assert_true(active.active && !active.pending)
  for state in [cancelled, retry, active] {
    assert_true(transition(state, Finished(waiting.request, None)) == state)
    assert_true(
      transition(state, Finished(waiting.request, Some("late"))) == state,
    )
  }
  let preview = transition(active, Request(false))
  assert_true(!preview.active && !preview.pending)
  assert_true(transition(preview, Request(true)).pending)
}

///|
test "entry activation between the first paint and slider focus only retries after escape" {
  let first_paint = entered(calibration())
  assert_true(first_paint.active && first_paint.display is None)
  assert_true(transition(first_paint, Request(true)) == first_paint)
  let cancelled = transition(first_paint, Cancel)
  let retry = transition(cancelled, Request(true))
  assert_true(retry.pending && !retry.active)
  assert_eq(retry.request, first_paint.request + 1)
  assert_true(transition(retry, Request(true)) == retry)
}

///|
test "a stale fullscreen measurement cannot be confirmed or restored" {
  let d = desktop()
  let start = transition(entered(calibration()), Observed(d))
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
  assert_eq(entered(left).distance, "")
  assert_true(transition(ok, Observed(d)) == ok)
  let restored = transition(ok, BufferChanged(d))
  assert_true(restored.confirmed is None)
  assert_eq(restored.distance, "")
  assert_true(transition(restored, Confirm(d, 428)).confirmed is None)
}

///|
test "only one request can be pending and stale completions cannot change a later session" {
  let first = transition(calibration(), Request(true))
  assert_true(first.pending && !first.active)
  assert_true(transition(first, Request(true)) == first)
  let rejected = transition(first, Finished(first.request, Some("denied")))
  assert_true(!rejected.pending && !rejected.active)
  let retry = transition(rejected, Request(true))
  assert_true(transition(retry, Finished(first.request, None)) == retry)
  let granted = transition(retry, Finished(retry.request, None))
  let active = transition(granted, Observed(desktop()))
  let leaving = transition(active, Request(false))
  assert_true(leaving.pending && leaving.active)
  assert_true(transition(leaving, Request(false)) == leaving)
  let failed = transition(leaving, Finished(leaving.request, Some("failed")))
  assert_true(failed.active && !failed.pending)
  let exit = transition(failed, Request(false))
  let again = entered(transition(exit, Left))
  let d = desktop()
  let ready = transition(transition(again, Observed(d)), Distance("500"))
  let ok = transition(ready, Confirm(d, 400))
  assert_true(ok.confirmed is Some(_))
  for id in [first.request, retry.request, exit.request] {
    assert_true(transition(ok, Finished(id, Some("late"))) == ok)
    assert_true(transition(ok, Finished(id, None)) == ok)
  }
}

///|
test "display buffer gate reports only undersized training buffers" {
  let base = calibration()
  let d = desktop()
  assert_true(display_buffer_gate(base) is None)
  assert_true(display_buffer_gate({ ..base, display: Some(d), }) is None)
  let small = {
    ..d,
    width: 390.0,
    height: 844.0,
    pixels_x: 390,
    pixels_y: 844,
  }
  assert_true(
    display_buffer_gate({ ..base, display: Some(small), }) is Some((390, 844)),
  )
  let dpr2 = {
    ..d,
    width: 390.0,
    height: 844.0,
    pixels_x: 780,
    pixels_y: 1688,
  }
  assert_true(display_buffer_gate({ ..base, display: Some(dpr2), }) is None)
}
