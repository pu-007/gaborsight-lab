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
priv struct TrainingSwitchItem {
  label : String
  href : String
  aria_label : String
}

///|
priv struct TrainingSwitchSection {
  title : String
  items : Array[TrainingSwitchItem]
}

///|
fn training_switch_item(
  label : String,
  href : String,
  aria_label : String,
) -> TrainingSwitchItem {
  { label, href, aria_label, }
}

///|
/// Switch-menu inventory grouped by protocol. Short visible labels keep the
/// expanded panel from repeating long protocol names; accessible names keep
/// the complete destination wording.
fn training_switch_sections(slot : SessionSlot) -> Array[TrainingSwitchSection] {
  let clear_demo_aria = if clear_science() is Some(_) {
    "进入清晰图像演示"
  } else {
    "清晰图像演示（依赖未核验）"
  }
  let clear_full_aria = if clear_science() is Some(_) {
    "进入清晰图像实验"
  } else {
    "清晰图像实验（依赖未核验）"
  }
  let sections : Array[TrainingSwitchSection] = [
    {
      title: "入口",
      items: [
        training_switch_item(
          "返回实验大厅", "./#modes", "返回实验大厅",
        ),
        training_switch_item("历史记录", "?view=history", "历史记录"),
        training_switch_item(
          "备份与恢复", "?mode=backup", "备份与恢复",
        ),
      ],
    },
    {
      title: "单图检测",
      items: [
        training_switch_item(
          "训练",
          TrainingMode::SingleTarget.href(slot),
          "进入单图训练",
        ),
        training_switch_item(
          "实验配置",
          Single.config_href(slot),
          "实验配置 · " + Single.label(),
        ),
      ],
    },
    {
      title: "清晰图像",
      items: [
        training_switch_item(
          "演示",
          TrainingMode::ClearImage.href(slot),
          clear_demo_aria,
        ),
        training_switch_item(
          "完整实验",
          TrainingMode::ClearFullImage.href(slot),
          clear_full_aria,
        ),
        training_switch_item(
          "实验配置",
          ClearFull.config_href(slot),
          "实验配置 · " + ClearFull.label(),
        ),
      ],
    },
  ]
  let triplet_groups : Array[
    (String, TripletProtocol, TripletProtocol, ExperimentKind),
  ] = [
    (
      "中心对比度",
      CenterContrast,
      CenterContrastFull,
      TripletCenterContrast,
    ),
    (
      "侧翼间距（探索性）",
      FlankerSpacing,
      FlankerSpacingFull,
      TripletFlankerSpacing,
    ),
    (
      "无侧翼对照",
      UnflankedControl,
      UnflankedControlFull,
      TripletUnflankedControl,
    ),
  ]
  for group in triplet_groups {
    let (title, demo, full, kind) = group
    sections.push({
      title,
      items: [
        training_switch_item("演示 4 题", demo.href(slot), demo.label()),
        training_switch_item("完整实验", full.href(slot), full.label()),
        training_switch_item(
          "实验配置",
          kind.config_href(slot),
          "实验配置 · " + kind.label(),
        ),
      ],
    })
  }
  sections.push({
    title: "移图实验",
    items: [
      training_switch_item(
        "训练",
        TrainingMode::MovingGabor.href(slot),
        "进入移图训练",
      ),
      training_switch_item(
        "实验配置",
        Moving.config_href(slot),
        "实验配置 · " + Moving.label(),
      ),
    ],
  })
  sections.push({
    title: "拥挤实验",
    items: [
      training_switch_item(
        "中心存在性",
        TrainingMode::Crowding.href(slot),
        "进入拥挤训练",
      ),
      training_switch_item(
        "方向识别",
        TrainingMode::CrowdingDirection.href(slot),
        "进入拥挤方向识别",
      ),
      training_switch_item(
        "实验配置 · 中心存在性",
        ExperimentKind::Crowding.config_href(slot),
        "实验配置 · " + ExperimentKind::Crowding.label(),
      ),
      training_switch_item(
        "实验配置 · 方向识别",
        ExperimentKind::CrowdingDirection.config_href(slot),
        "实验配置 · " + ExperimentKind::CrowdingDirection.label(),
      ),
    ],
  })
  sections
}

///|
/// Complete switch-menu inventory. The page exposes these links inside a
/// collapsed native details element instead of a flat navigation wall.
#warnings("-unused_value")
fn training_switch_entries(slot : SessionSlot) -> Array[(String, String)] {
  let entries : Array[(String, String)] = []
  for section in training_switch_sections(slot) {
    for item in section.items {
      entries.push((item.aria_label, item.href))
    }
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
  let current_href = match current {
    Some(mode) => Some(mode.href(slot))
    None => None
  }
  let groups : Array[@rabbita.Html] = []
  for section in training_switch_sections(slot) {
    let items : Array[@rabbita.Html] = []
    for item in section.items {
      let suffix = if current_href == Some(item.href) {
        " · 当前"
      } else {
        ""
      }
      items.push(
        @html.a(
          href=item.href,
          attrs=@html.Attrs::build().aria_label(item.aria_label + suffix),
          escape=true,
          item.label + suffix,
        ),
      )
    }
    groups.push(
      @html.div(
        class="training-switch-group",
        [@html.strong(section.title), ..items],
      ),
    )
  }
  @html.nav(
    class="tools training-entry training-switch",
    attrs=@html.Attrs::build().aria_label("训练模式"),
    [
      @html.details(class="training-switch-details", [
        @html.summary("切换实验与设置"),
        @html.div(class="training-switch-menu", groups),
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
priv struct TrainingTaskInfo {
  stop_text : String
  settings : Array[String]
  caveat : String
  demo : Bool
}

///|
fn training_task_mode(task_name : String, trial : Trial) -> TrainingMode {
  match trial.plan.triplet {
    Some(condition) => Triplet(condition.protocol)
    None =>
      match trial.plan.clear_stimulus {
        Some(_) =>
          if trial_is_clear_full(trial) || task_name == ClearFullImage.label() {
            ClearFullImage
          } else {
            ClearImage
          }
        None =>
          match trial.plan.moving {
            Some(_) => MovingGabor
            None =>
              match trial.plan.crowding {
                Some(_) =>
                  if trial.plan.crowding_direction == Some(true) {
                    CrowdingDirection
                  } else {
                    Crowding
                  }
                None => SingleTarget
              }
          }
      }
  }
}

///|
fn training_task_config(
  mode : TrainingMode,
  slot : SessionSlot,
  trial : Trial,
) -> ExperimentConfig? {
  match trial.config_snapshot {
    Some(config) => Some(config)
    None =>
      match mode {
        Triplet(protocol) =>
          if protocol.is_full() {
            Some(default_config_for(triplet_protocol_kind(protocol), slot))
          } else {
            None
          }
        ClearImage => None
        ClearFullImage => Some(default_config_for(ClearFull, slot))
        SingleTarget => Some(default_config_for(Single, slot))
        MovingGabor => Some(default_config_for(Moving, slot))
        Crowding => Some(default_config_for(Crowding, slot))
        CrowdingDirection => Some(default_config_for(CrowdingDirection, slot))
      }
  }
}

///|
/// Protocol summary, stop rule and demonstration settings derived from the
/// active mode, configuration and trial plan.
fn training_task_info(
  task_name : String,
  slot : SessionSlot,
  trial : Trial,
  mode : TrainingMode?,
  config : ExperimentConfig?,
) -> TrainingTaskInfo {
  let resolved_mode = match mode {
    Some(mode) => mode
    None => training_task_mode(task_name, trial)
  }
  let resolved_config = match config {
    Some(config) => Some(config)
    None => training_task_config(resolved_mode, slot, trial)
  }
  match resolved_mode {
    Triplet(protocol) => {
      let cfg = match resolved_config {
        Some(cfg) => cfg
        None => default_config_for(triplet_protocol_kind(protocol), slot)
      }
      let caveat = if protocol.is_spacing() {
        triplet_spacing_experimental_note
      } else {
        ""
      }
      if protocol.is_full() {
        let record = cfg.staircase_record()
        {
          stop_text: protocol_stop_summary(record, demo=false),
          settings: [],
          caveat,
          demo: false,
        }
      } else {
        let record = triplet_demo_config_record(protocol)
        {
          stop_text: protocol_stop_summary(record, demo=true),
          settings: [triplet_protocol_copy(protocol, config=cfg).instructions],
          caveat,
          demo: true,
        }
      }
    }
    ClearImage =>
      {
        stop_text: "演示协议 · 最多 " +
        single_plan_count.to_string() +
        " 题",
        settings: [clear_demo_protocol_copy().instructions],
        caveat: "",
        demo: true,
      }
    _ =>
      match resolved_config {
        Some(cfg) => {
          let record = cfg.staircase_record()
          {
            stop_text: protocol_stop_summary(record, demo=false),
            settings: [],
            caveat: "",
            demo: false,
          }
        }
        None => { stop_text: "", settings: [], caveat: "", demo: false, }
      }
  }
}

///|
/// First-screen task summary: current task/session, the protocol's stop rule,
/// how to answer, then the fullscreen calibration action. Full staircase
/// details live in the folded configuration panel; demonstration protocols
/// expose the same folded settings entry derived from their fixed record.
#warnings("-unused_value")
fn training_task_card(
  task_name : String,
  slot : SessionSlot,
  trial : Trial,
  phase : SessionPhase,
  answer : String,
  calibrate : @cmd.Emit[CalibrationMsg],
  storage_blocked~ : Bool = false,
  mode? : TrainingMode,
  config? : ExperimentConfig,
) -> @rabbita.Html {
  let info = training_task_info(task_name, slot, trial, mode, config)
  let protocol_nodes : Array[@rabbita.Html] = [
    @html.p(class="training-task-protocol", info.stop_text),
  ]
  if !info.caveat.is_empty() {
    protocol_nodes.push(
      @html.p(class="training-task-caveat warning", info.caveat),
    )
  }
  let demo_settings : Array[@rabbita.Html] = if info.demo &&
    !info.settings.is_empty() {
    [
      @html.div(class="training-config training-demo-config", [
        @html.details(
          [
            @html.summary("本次设置"),
            ..info.settings.map(line => @html.p(line)),
          ],
        ),
      ]),
    ]
  } else {
    []
  }
  @html.section(
    class="training-task-card",
    [
      @html.small(class="training-kicker", "当前任务"),
      @html.p(class="training-task-meta", [
        @html.strong(task_name),
        @html.span(" · 会话 " + slot.name()),
        @html.span(
          " · " + session_status_short(trial, phase, storage_blocked~),
        ),
      ]),
      ..protocol_nodes,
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
      ..demo_settings,
    ],
  )
}

///|
#warnings("-unused_value")
fn training_config_panel(
  config : ExperimentConfig,
  slot : SessionSlot,
  notice~ : String = "",
) -> @rabbita.Html {
  let detail_lines = config_protocol_detail_lines(config)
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
          ..detail_lines.map(line => {
            @html.p(line, class="training-config-condition")
          }),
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
        class="training-config-edit",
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
