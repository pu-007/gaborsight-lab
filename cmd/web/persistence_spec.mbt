///|
#derive(Eq, ToJson, FromJson)
priv enum SessionSlot {
  SessionA
  SessionB
}

///|
#derive(Eq)
priv struct TrialStorage {
  slot : SessionSlot
  revision : String
  algorithm : String
  frequency_cpd : Double?
  triplet : TripletProtocol?
}

///|
/// Load a versioned boundary for this slot and protocol. Reject unreadable or
/// incompatible records before starting. An open attempt becomes one invalid
/// attempt and retains the plan. Calibration always belongs to the new page.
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
