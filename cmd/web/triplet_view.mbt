///|
fn TrainingMode::triplet(self : TrainingMode) -> TripletProtocol? {
  match self {
    Triplet(protocol) => Some(protocol)
    _ => None
  }
}

///|
fn TrainingMode::href(self : TrainingMode, slot : SessionSlot) -> String {
  match self {
    Triplet(protocol) => protocol.href(slot)
    ClearImage => "?mode=clear&session=" + slot.name()
    ClearFullImage => "?mode=clear-full&session=" + slot.name()
    SingleTarget => "?mode=single&session=" + slot.name()
    MovingGabor => "?mode=moving&session=" + slot.name()
    Crowding => "?mode=crowding&session=" + slot.name()
    CrowdingDirection => "?mode=crowding-direction&session=" + slot.name()
  }
}

///|
fn TrainingMode::label(self : TrainingMode) -> String {
  match self {
    SingleTarget => "单图检测"
    Triplet(protocol) => protocol.label()
    ClearImage => "清晰图像演示"
    ClearFullImage => "清晰图像实验"
    MovingGabor => "移图训练"
    Crowding => "拥挤训练"
    CrowdingDirection => "拥挤方向识别"
  }
}

///|
fn training_mode_links(slot : SessionSlot) -> Array[(String, String)] {
  let links : Array[(String, String)] = [
    ("进入单图训练", TrainingMode::SingleTarget.href(slot)),
  ]
  for protocol in [CenterContrast, FlankerSpacing, UnflankedControl] {
    links.push((protocol.label(), protocol.href(slot)))
  }
  let triplets : Array[TripletProtocol] = [
    CenterContrastFull,
    FlankerSpacingFull,
    UnflankedControlFull,
  ]
  for protocol in triplets {
    links.push((protocol.label(), protocol.href(slot)))
  }
  let clear_label = if clear_science() is Some(_) {
    "进入清晰图像演示"
  } else {
    "清晰图像演示（依赖未核验）"
  }
  let clear_full_label = if clear_science() is Some(_) {
    "进入清晰图像实验"
  } else {
    "清晰图像实验（依赖未核验）"
  }
  links.push((clear_label, TrainingMode::ClearImage.href(slot)))
  links.push((clear_full_label, TrainingMode::ClearFullImage.href(slot)))
  links.push(("进入移图训练", TrainingMode::MovingGabor.href(slot)))
  links.push(("进入拥挤训练", TrainingMode::Crowding.href(slot)))
  links.push(
    ("进入拥挤方向识别", TrainingMode::CrowdingDirection.href(slot)),
  )
  links
}

///|
fn training_config_links(slot : SessionSlot) -> Array[(String, String)] {
  let kinds : Array[ExperimentKind] = [
    Single,
    ClearFull,
    TripletCenterContrast,
    TripletFlankerSpacing,
    TripletUnflankedControl,
    Moving,
    Crowding,
    CrowdingDirection,
  ]
  kinds.map(kind => ("实验配置 · " + kind.label(), kind.config_href(slot)))
}

///|
/// Complete switch-menu inventory. The page exposes these links inside a
/// collapsed native details element instead of a flat navigation wall.
fn training_switch_entries(slot : SessionSlot) -> Array[(String, String)] {
  let entries : Array[(String, String)] = [
    ("返回实验大厅", "./#modes"),
    ("历史记录", "?view=history"),
    ("备份与恢复", "?mode=backup"),
  ]
  for entry in training_mode_links(slot) {
    entries.push(entry)
  }
  for entry in training_config_links(slot) {
    entries.push(entry)
  }
  entries
}

///|
fn training_links(
  slot? : SessionSlot,
  current? : TrainingMode,
) -> @rabbita.Html {
  let slot = match slot {
    Some(slot) => slot
    None => SessionA
  }
  let current_label = match current {
    Some(mode) => mode.label()
    None => "切换模式"
  }
  let current_href = match current {
    Some(mode) => Some(mode.href(slot))
    None => None
  }
  let entries = training_switch_entries(slot)
  @html.nav(
    class="tools training-entry training-switch",
    attrs=@html.Attrs::build().aria_label("训练模式"),
    [
      @html.details(class="training-switch-details", [
        @html.summary("切换实验与设置"),
        @html.div(class="training-switch-menu", [
          @html.div(
            class="training-switch-group",
            [
              @html.strong("入口"),
              ..entries[:3].map(entry => {
                let (label, href) = entry
                @html.a(href~, escape=true, label)
              }),
            ],
          ),
          @html.div(
            class="training-switch-group",
            [
              @html.strong("训练模式 · " + current_label),
              ..entries[3:15].map(entry => {
                let (label, href) = entry
                let label = if current_href == Some(href) {
                  label + " · 当前"
                } else {
                  label
                }
                @html.a(href~, escape=true, label)
              }),
            ],
          ),
          @html.div(
            class="training-switch-group",
            [
              @html.strong("实验配置"),
              ..entries[15:].map(entry => {
                let (label, href) = entry
                @html.a(href~, escape=true, label)
              }),
            ],
          ),
        ]),
      ]),
    ],
  )
}

///|
#warnings("-unused_value")
fn training_session_bar(
  mode : TrainingMode,
  slot : SessionSlot,
  legacy? : Array[(String, String)],
) -> @rabbita.Html {
  let slots : Array[@rabbita.Html] = [SessionA, SessionB].map(candidate => {
    let label = "会话 " + candidate.name()
    @html.a(
      href=mode.href(candidate),
      class=if candidate == slot {
        "training-slot current"
      } else {
        "training-slot"
      },
      escape=true,
      label,
    )
  })
  let legacy_links = match legacy {
    Some(entries) =>
      entries.map(entry => {
        let (label, href) = entry
        @html.a(href~, escape=true, label)
      })
    None => []
  }
  @html.nav(
    class="tools training-session-nav",
    attrs=@html.Attrs::build().aria_label("会话切换"),
    [
      @html.span(class="training-session-label", "会话"),
      ..slots,
      ..legacy_links,
    ],
  )
}

///|
/// First-screen task summary: current task/session, how to answer, then the
/// fullscreen calibration action. Full staircase details live in the folded
/// configuration panel instead of the default view.
#warnings("-unused_value")
fn training_task_card(
  task_name : String,
  slot : SessionSlot,
  trial : Trial,
  phase : SessionPhase,
  answer : String,
  calibrate : @cmd.Emit[CalibrationMsg],
  storage_blocked~ : Bool = false,
) -> @rabbita.Html {
  @html.section(class="training-task-card", [
    @html.small(class="training-kicker", "当前任务"),
    @html.p(class="training-task-meta", [
      @html.strong(task_name),
      @html.span(" · 会话 " + slot.name()),
      @html.span(" · " + session_status_short(trial, phase, storage_blocked~)),
    ]),
    @html.div(class="training-howto", [
      @html.strong("如何回答"),
      @html.p(answer),
    ]),
    @html.div(class="training-next", [
      @html.button(
        id="enter",
        class="primary training-calibrate",
        on_click=calibrate(Request(true)),
        "全屏校准",
      ),
      @html.a(
        href="./#modes",
        class="training-lobby-link",
        escape=true,
        "返回实验大厅",
      ),
    ]),
  ])
}

///|
#warnings("-unused_value")
fn training_config_panel(
  config : ExperimentConfig,
  slot : SessionSlot,
  notice~ : String = "",
) -> @rabbita.Html {
  @html.div(
    id="config-summary-block",
    class="config-summary-block training-config",
    [
      @html.small(
        "实验配置 · " +
        config.preset.label() +
        " · " +
        config.config_version +
        " · 协议 " +
        config.protocol_id +
        " v" +
        config.protocol_version.to_string(),
      ),
      @html.p(
        "本次会话使用独立配置快照；实验开始后的配置不会改变已有历史。",
      ),
      @html.details(
        [
          @html.summary("本次设置"),
          ..config_summary_lines(config).map(line => @html.p(line)),
          @html.p(
            config_first_target_preview(config, slot),
            class="config-preview",
          ),
        ],
      ),
      ..if !notice.is_empty() {
        [@html.p(id="config-draft-notice", class="warning", notice)]
      } else {
        []
      },
      @html.a(
        href=config.kind.config_href(slot),
        escape=true,
        "查看或编辑实验配置",
      ),
    ],
  )
}

///|
fn triplet_instructions(protocol : TripletProtocol) -> Array[@rabbita.Html] {
  [@html.p(triplet_protocol_copy(protocol).instructions)]
}
