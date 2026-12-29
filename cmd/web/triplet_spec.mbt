///|
/// The matched control has the same center, timing and contrast staircase.
#derive(Eq, ToJson, FromJson)
priv enum TripletProtocol {
  CenterContrast
  FlankerSpacing
  UnflankedControl
  CenterContrastFull
  FlankerSpacingFull
  UnflankedControlFull
}

///|
#derive(Eq, ToJson, FromJson)
priv struct FlankerDistance {
  value : Double
  unit : String
  center_to_flanker_deg : Double
  flanker_span_deg : Double
}

///|
/// Plan-level stimulus settings. The center contrast and target interval are
/// stored on TrialPlan. The measured viewport is stored on each attempt.
#derive(Eq, ToJson, FromJson)
priv struct TripletCondition {
  protocol : TripletProtocol
  spacing : FlankerDistance?
  frequency_cpd : Double
  sigma_u_deg : Double
  sigma_v_deg : Double
  direction_deg : Double
  phase_deg : Double
  support_radius_deg : Double
  axis : String
  flank_contrast : Double?
  background_linear : Double
  quantization : String
}

///|
#derive(Eq, ToJson, FromJson)
priv struct TrialWindow {
  left_px : Int32
  top_px : Int32
  width_px : Int32
  height_px : Int32
}

///|
#derive(Eq, ToJson, FromJson)
priv struct TrialPlacement {
  x_deg : Double
  y_deg : Double
  support : TrialWindow
}

///|
/// Both intervals use this one pair of flankers and the same output window.
/// The center is added to exactly the interval specified by TrialPlan.target.
#derive(Eq, ToJson, FromJson)
priv struct TripletLayout {
  left : TrialPlacement?
  right : TrialPlacement?
  center : TrialPlacement
  output : TrialWindow
}
