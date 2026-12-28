///|
fn append_triplet_csv(
  cells : Array[String],
  protocol : TripletProtocol,
  attempt : TrialAttempt,
) -> Unit {
  let condition = attempt.plan_snapshot.bind(plan => plan.triplet)
  let spacing = condition.bind(condition => condition.spacing)
  let number = (value : Double?) => value.map(Double::to_string).unwrap_or("")
  let timestamp = (time : Double?) => {
    match time {
      Some(ms) => @json.to_json(ms)
      None => @json.to_json(time)
    }
  }
  let timing : Json = {
    "first_requested_at": attempt.first_requested_at,
    "first_presented_at": timestamp(attempt.first_presented_at),
    "first_due_at": timestamp(attempt.first_due_at),
    "gap_started_at": timestamp(attempt.gap_started_at),
    "gap_due_at": timestamp(attempt.gap_due_at),
    "second_requested_at": timestamp(attempt.second_requested_at),
    "second_presented_at": timestamp(attempt.second_presented_at),
    "second_due_at": timestamp(attempt.second_due_at),
    "response_started_at": timestamp(attempt.response_started_at),
    "response_deadline_at": timestamp(attempt.response_deadline_at),
    "interrupted_at": timestamp(attempt.interrupted_at),
    "responded_at": timestamp(attempt.responded_at),
  }
  cells.append([
    protocol.id(),
    triplet_protocol_version.to_string(),
    protocol.unit(),
    spacing.map(value => value.unit).unwrap_or(""),
    number(spacing.map(value => value.value)),
    number(spacing.map(value => value.center_to_flanker_deg)),
    number(spacing.map(value => value.flanker_span_deg)),
    number(attempt.staircase_before.bind(state => state.spacing_lambda)),
    number(attempt.staircase_after.bind(state => state.spacing_lambda)),
    (attempt.target == First).to_string(),
    (attempt.target == Second).to_string(),
    condition.map(value => @json.to_json(value).stringify()).unwrap_or(""),
    attempt.layout.map(value => @json.to_json(value).stringify()).unwrap_or(""),
    attempt.plan_snapshot
    .map(value => @json.to_json(value).stringify())
    .unwrap_or(""),
    timing.stringify(),
  ])
}
