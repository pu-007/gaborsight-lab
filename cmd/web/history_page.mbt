///|
fn history_empty_filters() -> HistoryFilters {
  {
    mode_id: "",
    protocol_id: "",
    kind_filter: "",
    status_filter: "",
    from_date: "",
    to_date: "",
    sort_desc: true,
    selected_id: "",
    log_scale: false,
    trend_group: "",
    compare_group: "",
  }
}

///|
fn history_ensure_selection(
  filters : HistoryFilters,
  sessions : Array[HistorySession],
) -> HistoryFilters {
  let filtered = history_filter_sessions(sessions, filters)
  let mut still_visible = false
  for session in filtered {
    if session.id == filters.selected_id {
      still_visible = true
      break
    }
  }
  if still_visible {
    return filters
  }
  if filtered.is_empty() {
    { ..filters, selected_id: "", }
  } else {
    { ..filters, selected_id: filtered[0].id, }
  }
}

///|
fn history_initial_filters(sessions : Array[HistorySession]) -> HistoryFilters {
  let filters = history_empty_filters()
  let filtered = history_filter_sessions(sessions, filters)
  if filtered.is_empty() {
    filters
  } else {
    { ..filters, selected_id: filtered[0].id, }
  }
}

///|
fn history_update_filters(
  state : HistoryFilters,
  msg : HistoryMsg,
  sessions : Array[HistorySession],
) -> HistoryFilters {
  match msg {
    FilterMode(value) =>
      history_ensure_selection({ ..state, mode_id: value, }, sessions)
    FilterProtocol(value) =>
      history_ensure_selection({ ..state, protocol_id: value, }, sessions)
    FilterKind(value) =>
      history_ensure_selection({ ..state, kind_filter: value, }, sessions)
    FilterStatus(value) =>
      history_ensure_selection({ ..state, status_filter: value, }, sessions)
    FilterFrom(value) =>
      history_ensure_selection({ ..state, from_date: value, }, sessions)
    FilterTo(value) =>
      history_ensure_selection({ ..state, to_date: value, }, sessions)
    SortLatest =>
      history_ensure_selection({ ..state, sort_desc: true, }, sessions)
    SortEarliest =>
      history_ensure_selection({ ..state, sort_desc: false, }, sessions)
    SelectSession(id) => { ..state, selected_id: id, }
    ClearFilters => {
      let reset = { ..history_empty_filters(), log_scale: state.log_scale, }
      history_ensure_selection(reset, sessions)
    }
    ToggleScale => { ..state, log_scale: !state.log_scale, }
    SelectTrendGroup(key) => { ..state, trend_group: key, }
    SelectCompareGroup(key) => { ..state, compare_group: key, }
  }
}

///|
pub fn history_page() -> @rabbita.Val[@rabbita.Html] {
  history_install_chart_keyboard()
  let snapshot = history_bootstrap(history_now_ms())
  let initial = history_initial_filters(snapshot.sessions)
  let (state, emit) = @rabbita.create_pure_state(initial, update=(state, msg) => {
    history_update_filters(state, msg, snapshot.sessions)
  })
  state.view(state => history_view(snapshot, state, emit))
}
