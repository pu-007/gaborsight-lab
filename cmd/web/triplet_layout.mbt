///|
priv suberror TripletLayoutError {
  SupportClipped
}

///|
fn valid_spacing(value : Double) -> Bool {
  value >= 2 && value <= 6 && value * 2 == (value * 2).round()
}

///|
fn valid_full_spacing(value : Double) -> Bool {
  value >= 2 && value <= 8 && value * 2 == (value * 2).round()
}

///|
fn trial_geometry(
  cal : AttemptCalibration,
) -> @geometry.Display raise @geometry.GeometryError {
  @geometry.Display::new(
    reference_mm=cal.card_mm,
    reference_px=cal.card_buffer_px,
    distance_mm=cal.distance_mm,
  )
}

///|
fn TrialWindow::right(self : TrialWindow) -> Int32 {
  self.left_px + self.width_px
}

///|
fn triplet_placement(
  display : @geometry.Display,
  cal : AttemptCalibration,
  x_deg : Double,
  radius_deg : Double,
) -> TrialPlacement raise {
  let half_width = cal.width_buffer_px.to_double() / 2
  let half_height = cal.height_buffer_px.to_double() / 2
  // Science maps the requested angular support edges to the full buffer.
  // Round outwards so neither the samples nor the angular center get clipped.
  let left = (half_width + display.offset_px(position_deg=x_deg - radius_deg)).floor()
  let right = (half_width + display.offset_px(position_deg=x_deg + radius_deg)).ceil()
  let radius_px = display.offset_px(position_deg=radius_deg)
  let top = (half_height - radius_px).floor()
  let bottom = (half_height + radius_px).ceil()
  guard left >= 0 &&
    top >= 0 &&
    right <= cal.width_buffer_px.to_double() &&
    bottom <= cal.height_buffer_px.to_double() else {
    raise SupportClipped
  }
  {
    x_deg,
    y_deg: 0,
    support: {
      left_px: left.to_int(),
      top_px: top.to_int(),
      width_px: right.to_int() - left.to_int(),
      height_px: bottom.to_int() - top.to_int(),
    },
  }
}

///|
fn triplet_layout(
  cal : AttemptCalibration,
  condition : TripletCondition,
) -> TripletLayout raise {
  let display = trial_geometry(cal)
  let radius = condition.support_radius_deg
  let center = triplet_placement(display, cal, 0, radius)
  guard condition.spacing is Some(spacing) else {
    return { left: None, right: None, center, output: center.support, }
  }
  let left = triplet_placement(
    display,
    cal,
    -spacing.center_to_flanker_deg,
    radius,
  )
  let right = triplet_placement(
    display,
    cal,
    spacing.center_to_flanker_deg,
    radius,
  )
  let output : TrialWindow = {
    ..center.support,
    left_px: left.support.left_px,
    width_px: right.support.right() - left.support.left_px,
  }
  { left: Some(left), right: Some(right), center, output, }
}
