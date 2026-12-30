///|
/// Long-term history center data types. These are independent of the training
/// page state; one `HistorySession` is a read-only projection of a validated
/// checkpoint or an archived immutable snapshot.
#derive(Eq)
priv enum HistoryKind {
  DemoKind
  FullKind
}

///|
fn HistoryKind::key(self : HistoryKind) -> String {
  match self {
    DemoKind => "demo"
    FullKind => "full"
  }
}

///|
fn HistoryKind::label(self : HistoryKind) -> String {
  match self {
    DemoKind => "演示协议"
    FullKind => "完整实验"
  }
}

///|
priv enum HistoryStatus {
  CompletedStatus
  UserStoppedStatus
  InterruptedStatus
  InProgressStatus
  NotStartedStatus
}

///|
fn HistoryStatus::key(self : HistoryStatus) -> String {
  match self {
    CompletedStatus => "completed"
    UserStoppedStatus => "user_stopped"
    InterruptedStatus => "interrupted"
    InProgressStatus => "in_progress"
    NotStartedStatus => "not_started"
  }
}

///|
fn HistoryStatus::label(self : HistoryStatus) -> String {
  match self {
    CompletedStatus => "已完成"
    UserStoppedStatus => "主动停止"
    InterruptedStatus => "已中断"
    InProgressStatus => "进行中"
    NotStartedStatus => "尚未开始"
  }
}

///|
priv struct HistoryProblem {
  key : String
  title : String
  detail : String
}

///|
priv struct HistorySource {
  storage : TrialStorage
  key : String
  mode_id : String
  mode_label : String
  protocol_id : String
  protocol_label : String
  protocol_version : Int32?
  kind : HistoryKind
  legacy : Bool
  slot : String
  build_label : String
  build_source : String
}

///|
priv struct HistorySession {
  id : String
  origin : String
  source_key : String
  mode_id : String
  mode_label : String
  protocol_id : String
  protocol_label : String
  protocol_version : Int32?
  kind : HistoryKind
  legacy : Bool
  slot : String
  build_label : String
  build_source : String
  started_at_ms : Double?
  ended_at_ms : Double?
  archived_at_ms : Double?
  status : HistoryStatus
  stop_reason : String
  valid_count : Int32
  invalid_count : Int32
  open_count : Int32
  correct_count : Int32
  incorrect_count : Int32
  threshold : Double?
  threshold_unit : String
  threshold_reason : String
  threshold_reason_text : String
  log10_sd : Double?
  reversal_count : Int32
  used_reversal_count : Int32?
  bound_hit_count : Int32?
  frequency_cpd : Double?
  condition_summary : String
  calibration_signature : String
  calibration_label : String
  config_signature : String
  config_label : String
  condition_signature : String
  exploratory : Bool
  raw : String
  trial : Trial
}

///|
priv struct HistorySnapshot {
  sessions : Array[HistorySession]
  problems : Array[HistoryProblem]
  index_corrupt : Bool
}

///|
#derive(Eq)
priv enum TrialClass {
  ClassCorrect
  ClassIncorrect
  ClassInvalid
  ClassOpen
  ClassUnknown
}

///|
fn TrialClass::label(self : TrialClass) -> String {
  match self {
    ClassCorrect => "正确"
    ClassIncorrect => "错误"
    ClassInvalid => "无效"
    ClassOpen => "未结算"
    ClassUnknown => "未判定"
  }
}

///|
priv struct StaircaseMarker {
  attempt_id : Int32
  plan_id : Int32
  x_index : Int32
  level : Double
  after_level : Double?
  trial_class : TrialClass
  invalid_reason : String
  reversal : Bool
  calibration_epoch : Int32
  answer_text : String
  step_text : String
}

///|
priv struct StaircaseData {
  markers : Array[StaircaseMarker]
  unit : String
  threshold : Double?
  threshold_label : String
  reversal_count : Int32
  has_invalid : Bool
  log_supported : Bool
  y_min : Double
  y_max : Double
}

///|
#derive(Eq)
priv struct HistoryFilters {
  mode_id : String
  protocol_id : String
  kind_filter : String
  status_filter : String
  from_date : String
  to_date : String
  sort_desc : Bool
  selected_id : String
  log_scale : Bool
  trend_group : String
  compare_group : String
}

///|
priv enum HistoryMsg {
  FilterMode(String)
  FilterProtocol(String)
  FilterKind(String)
  FilterStatus(String)
  FilterFrom(String)
  FilterTo(String)
  SortLatest
  SortEarliest
  SelectSession(String)
  ClearFilters
  ToggleScale
  SelectTrendGroup(String)
  SelectCompareGroup(String)
}

///|
priv struct TrendPoint {
  session_id : String
  effective_time_ms : Double?
  time_note : String
  threshold : Double
  unit : String
  log10_sd : Double?
  status : HistoryStatus
  protocol_label : String
  condition_summary : String
}

///|
priv struct TrendGroup {
  key : String
  label : String
  caveat : String
  points : Array[TrendPoint]
}

///|
priv struct TrendExcluded {
  session_id : String
  label : String
  reason : String
}

///|
priv struct TrendReport {
  groups : Array[TrendGroup]
  excluded : Array[TrendExcluded]
  rules : Array[String]
}

///|
priv struct ComparisonItem {
  session_id : String
  condition_key : String
  condition_label : String
  threshold : Double
  unit : String
  time_ms : Double?
  protocol_label : String
}

///|
priv struct ComparisonGroup {
  key : String
  label : String
  items : Array[ComparisonItem]
  caveat : String
}

///|
priv struct ComparisonReport {
  groups : Array[ComparisonGroup]
  refused : Array[String]
}
