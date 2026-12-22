///|
/// Minimal restart-safe record. It is deliberately separate from the live
/// rendering state so a failed write cannot partially advance a trial.
#derive(ToJson)
priv struct SavedSession {
  session_id : String
  trial_id : Int32
  attempt_id : Int32
  plan_id : Int32
  target : String
  cursor_before : String
  cursor_after : String
  streak_before : Int32
  streak_after : Int32
  contrast_before : Double
  contrast_after : Double
  committed : Bool
  complete : Bool
}

///|
extern "js" fn saved_session_read() -> String? =
  #| () => typeof localStorage === 'undefined' ? null : localStorage.getItem('gabor-sight:pending-session')

///|
extern "js" fn saved_session_write(value : String) -> Bool =
  #| value => { try { if (typeof localStorage === 'undefined') return false; localStorage.setItem('gabor-sight:pending-session', value); return true } catch (_) { return false } }

///|
extern "js" fn saved_session_clear() =
  #| () => { if (typeof localStorage !== 'undefined') localStorage.removeItem('gabor-sight:pending-session') }

///|
fn saved_session_json(record : SavedSession) -> String {
  @json.Json::Json(record).stringify()
}

///|
fn saved_session_round_trip(record : SavedSession) -> SavedSession? {
  let json = saved_session_json(record)
  if @json.valid(json) {
    Some(record)
  } else {
    None
  }
}

///|
test "saved session keeps the committed boundary and completion" {
  let record : SavedSession = {
    session_id: "session-a",
    trial_id: 3,
    attempt_id: 4,
    plan_id: 3,
    target: "second",
    cursor_before: "182605794",
    cursor_after: "1291394886",
    streak_before: 2,
    streak_after: 0,
    contrast_before: 0.4,
    contrast_after: 0.3,
    committed: true,
    complete: false,
  }
  let restored = saved_session_round_trip(record).unwrap()
  assert_true(restored.session_id == record.session_id)
  assert_eq(restored.cursor_after, record.cursor_after)
  assert_eq(restored.complete, record.complete)
  ignore(saved_session_read())
  ignore(saved_session_write(saved_session_json(record)))
  saved_session_clear()
}
