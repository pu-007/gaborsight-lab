///|
#derive(Eq, ToJson, FromJson)
priv enum SessionSlot {
  SessionA
  SessionB
}

///|
#derive(Eq)
priv enum TrainingMode {
  SingleTarget
  Triplet(TripletProtocol)
  ClearImage
  ClearFullImage
  MovingGabor
  Crowding
  CrowdingDirection
}

///|
#derive(Eq)
priv struct TrialStorage {
  slot : SessionSlot
  build : ScienceBuild
  algorithm : String
  frequency_cpd : Double?
  mode : TrainingMode
  config_fingerprint : String?
}

///|
/// Load a versioned boundary for this slot and protocol. Reject unreadable or
/// incompatible records before starting. The checkpoint's plans and attempts
/// must match the configured Science build. Formal calibration must be possible
/// under the card-width confirmation rule and unchanged within a batch.
/// An open attempt becomes one invalid attempt and retains the plan in the
/// returned view. Calibration
/// belongs to the new page. The caller can also use this view for a read-only
/// history while preserving the bytes of its original checkpoint.
declare fn restore_trial(storage : TrialStorage, raw : String) -> Trial?

///|
/// The start and terminal boundaries write the whole record before the caller
/// adopts the transition. Intermediate presentation events need no write.
declare fn save_trial_before_adopting(
  previous : Trial,
  next : Trial,
  storage : TrialStorage?,
  write : (String, String) -> Bool,
) -> Bool
