///|
/// CSS content box (px), canvas backing store (px), available ruler width
/// (CSS px) and transient browser conditions. No physical resolution inferred.
#derive(Eq)
priv struct Display {
  width : Double
  height : Double
  pixels_x : Int32
  pixels_y : Int32
  available : Int32
  focused : Bool
  conditions : String
}

///|
#derive(Eq)
priv struct Inputs {
  card_mm : Double
  card_pixels : Double
  distance_mm : Double
}

///|
#derive(Eq)
priv struct Calibration {
  active : Bool
  // Never recycle an outstanding request number on exit or restart.
  request : Int32
  pending : Bool
  display : Display?
  width : Int32
  distance : String
  confirmed : Inputs?
  notice : String
}

///|
priv enum CalibrationMsg {
  // An exit while entering cancels immediately, without waiting for the API.
  Request(Bool)
  Cancel
  // Only a matching API promise can grant entry, never fullscreenchange.
  Finished(Int32, String?)
  CleanupFailed(Int32)
  CleanupExited(Int32)
  Left
  Observed(Display)
  // At least one dimension changed, even if the final sample looks identical.
  BufferChanged(Display)
  Adjust(Int32)
  Distance(String)
  Confirm(Display, Double)
  Restart
}

///|
/// A positive, finite viewing distance in millimetres. Preserve fractional pixels.
declare fn prepare(
  display : Display,
  card_css : Double,
  distance : String,
) -> Inputs?

///|
declare fn calibration() -> Calibration

///|
/// Only a fresh confirmation in unchanged, focused fullscreen may produce inputs.
declare fn transition(
  state : Calibration,
  event : CalibrationMsg,
) -> Calibration
