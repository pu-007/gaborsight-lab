///|
fn interval(state : Preview, first~ : Bool) -> @rabbita.Html {
  let target = state.target_first == first
  let flank = if state.protocol == Masking { "patch" } else { "" }
  @html.article([
    @html.small(if first { "时段 01" } else { "时段 02" }),
    @html.div(class="field", [
      @html.span(class=flank, ""),
      @html.span(class=if target { "patch" } else { "" }, ""),
      @html.span(class=flank, ""),
    ]),
    @html.strong(state.label(first~)),
  ])
}

///|
priv struct Training {
  storage : TrialStorage
  fresh : Trial
  practice : TrialPlan
  practice_at : (Int32) -> TrialPlan
  practice_count : Int32
  renderer : TrialRenderer
  advance : StaircaseAdvance
  config : ExperimentConfig?
}

///|
fn training_task_card_wired(
  task_name : String,
  slot : SessionSlot,
  trial : Trial,
  phase : SessionPhase,
  answer : String,
  calibrate : @cmd.Emit[CalibrationMsg],
  storage_blocked : Bool,
  mode : TrainingMode,
  config : ExperimentConfig?,
) -> @rabbita.Html {
  match config {
    Some(cfg) =>
      training_task_card(
        task_name,
        slot,
        trial,
        phase,
        answer,
        calibrate,
        storage_blocked~,
        mode~,
        config=cfg,
      )
    None =>
      training_task_card(
        task_name,
        slot,
        trial,
        phase,
        answer,
        calibrate,
        storage_blocked~,
        mode~,
      )
  }
}

///|
fn lab(
  training? : Training,
  triplet? : TripletProtocol,
  source_pending~ : Bool = false,
  clear_requested~ : Bool = false,
  moving_requested~ : Bool = false,
  crowding_requested~ : Bool = false,
  crowding_direction_requested~ : Bool = false,
  clear_full_requested~ : Bool = false,
  config_notice~ : String = "",
) -> @rabbita.Val[@rabbita.Html] {
  let initial : Preview = { protocol: Detection, target_first: true, }
  let training_page = training is Some(_)
  let clear_ready = (clear_requested || clear_full_requested) && training_page
  let clear_demo = clear_requested && training_page
  let (state, emit) = @rabbita.create_pure_state(initial, update~)
  let storage = training.map(fn(config) { config.storage })
  let training_config = match training {
    Some(config) => config.config
    None => None
  }
  let practice_at = match training {
    Some(config) => Some(config.practice_at)
    None => None
  }
  let practice_count = match training {
    Some(config) => config.practice_count
    None => 0
  }
  let has_legacy = match storage {
    Some(store) if store.key() != store.legacy_key() =>
      !read_trial_checkpoint(store.legacy_key()).is_empty()
    _ => false
  }
  let has_legacy_020 = match storage {
    Some(store) if store.build != science_020_build => {
      let previous : TrialStorage = { ..store, build: science_020_build, }
      previous.key() != store.key() &&
      previous.key() != store.legacy_key() &&
      !read_trial_checkpoint(previous.key()).is_empty()
    }
    _ => false
  }
  let has_legacy_030 = match storage {
    Some(store) if store.build != science_030_build &&
      (
        store.mode == SingleTarget ||
        store.mode == ClearImage ||
        store.mode.triplet() is Some(_)
      ) => {
      let previous : TrialStorage = { ..store, build: science_030_build, }
      previous.key() != store.key() &&
      previous.key() != store.legacy_key() &&
      !read_trial_checkpoint(previous.key()).is_empty()
    }
    _ => false
  }
  let has_legacy_040 = match storage {
    Some(store) if store.build != science_040_build => {
      let previous : TrialStorage = { ..store, build: science_040_build, }
      previous.key() != store.key() &&
      previous.key() != store.legacy_key() &&
      !read_trial_checkpoint(previous.key()).is_empty()
    }
    _ => false
  }
  let has_legacy_050 = match storage {
    Some(store) if store.build != science_050_build => {
      let previous : TrialStorage = { ..store, build: science_050_build, }
      previous.key() != store.key() &&
      previous.key() != store.legacy_key() &&
      !read_trial_checkpoint(previous.key()).is_empty()
    }
    _ => false
  }
  let has_legacy_single_source = match storage {
    Some(store) if store.mode == SingleTarget &&
      store.build == training_source_build =>
      !read_trial_checkpoint(
        single_storage(store.slot, triplet_legacy_build).key(),
      ).is_empty()
    _ => false
  }
  let (trial, storage_blocked, storage_base_raw) = match training {
    Some(config) => {
      let raw = read_trial_checkpoint(config.storage.key())
      if raw.is_empty() {
        (config.fresh, false, "")
      } else {
        match restore_trial(config.storage, raw) {
          Some(trial) => (trial, false, raw)
          None => (config.fresh, true, raw)
        }
      }
    }
    None => (trial_state(synthetic_plan(target=Second)), false, "")
  }
  let advance = training.map(fn(config) { config.advance })
  let renderer = training.map(fn(config) { config.renderer })
  let (screen, dispatch) = @rabbita.create_state(
    {
      calibration: calibration(),
      epoch: trial.last_calibration_epoch(),
      trial,
      practice: match training {
        Some(config) if config.practice_count > 0 =>
          Some(trial_state(config.practice))
        _ => None
      },
      practice_count,
      practice_completed: 0,
      config: training_config,
      config_notice,
      storage,
      storage_blocked,
      storage_notice: if storage_blocked {
        "本地会话记录无法读取或与当前版本不兼容。"
      } else {
        ""
      },
      pending_save: None,
      base_raw: storage_base_raw,
      save_in_flight: false,
      storage_conflict: false,
    },
    update=(state, event, emit) => {
      session_update(state, event, emit, renderer, advance, practice_at)
    },
    subscriptions=session_subscriptions,
  )
  let adjust = dispatch.map(fn(msg) { Calibrate(msg) })
  state.view2(screen, (s, session) => {
    let c = session.calibration
    if c.active {
      let extra = renderer.map(_ => trial_controls(session, dispatch))
      let attrs = if clear_ready {
        clear_mouse_controls(session, dispatch)
      } else {
        @html.Attrs::build()
      }
      return calibration_view(
        c,
        adjust,
        extra?,
        training_page~,
        clear_ready=clear_demo,
        attrs~,
      )
    }
    let is_home = !training_page &&
      !source_pending &&
      !clear_requested &&
      !clear_full_requested &&
      !moving_requested &&
      !crowding_requested &&
      !crowding_direction_requested &&
      triplet is None
    if is_home {
      return @html.main_(
        class="gs-home",
        [
          home_site_header(true, false, adjust),
          @html.div(
            class="notice",
            attrs=@html.Attrs::build().role("status"),
            c.notice,
          ),
          ..home_sections(s, emit, adjust),
          site_footer(),
        ],
      )
    }
    let header_calibrate = !training_page &&
      !((
        triplet is Some(_) ||
        source_pending ||
        clear_requested ||
        clear_full_requested
      ) &&
      !training_page)
    @html.main_(
      [
        home_site_header(false, header_calibrate, adjust),
        @html.div(
          class="notice",
          attrs=@html.Attrs::build().role("status"),
          c.notice,
        ),
        @html.h1(
          if moving_requested {
            "中间视标向哪个方向偏移？"
          } else if crowding_direction_requested {
            "中心 E 朝哪个方向开口？"
          } else if crowding_requested {
            "哪一段的中心格有 E？"
          } else if clear_requested || clear_full_requested {
            "哪一段的 Gabor 对比度更高？"
          } else {
            triplet
            .map(TripletProtocol::label)
            .unwrap_or("哪一段出现了中心目标？")
          },
        ),
        ..if training_page {
          let slot = match storage {
            Some(store) => store.slot
            None => SessionA
          }
          let answer = match training_config {
            Some(cfg) => protocol_answer_for_config(cfg)
            None =>
              match storage {
                Some(store) =>
                  match store.mode {
                    ClearImage => clear_demo_protocol_copy().answer
                    MovingGabor => moving_protocol_copy().answer
                    Crowding => crowding_protocol_copy().answer
                    CrowdingDirection =>
                      crowding_direction_protocol_copy().answer
                    Triplet(protocol) => protocol_answer_for_triplet(protocol)
                    _ => single_protocol_copy().answer
                  }
                None => single_protocol_copy().answer
              }
          }
          let task_name = match storage {
            Some(store) => store.mode.label()
            None => "单图检测"
          }
          let mode = match storage {
            Some(store) => store.mode
            None => SingleTarget
          }
          [
            training_task_card_wired(
              task_name,
              slot,
              session.trial,
              session.phase(),
              answer,
              adjust,
              session.storage_blocked,
              mode,
              training_config,
            ),
          ]
        } else if clear_full_requested {
          [
            @html.p(
              if training_page {
                match training_config {
                  Some(cfg) => clear_full_protocol_copy(config=cfg).instructions
                  None => clear_full_protocol_copy().instructions
                }
              } else {
                "当前构建缺少经过核验的 Science 来源，清晰图像实验暂不可用。"
              },
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else if clear_requested {
          [
            @html.p(
              if clear_ready {
                clear_demo_protocol_copy().instructions
              } else {
                "当前构建缺少经过核验的 Science 0.2.0 来源，清晰图像演示暂不可用。"
              },
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else if moving_requested {
          [
            @html.p(
              if training_page {
                match training_config {
                  Some(cfg) => protocol_copy_for_config(cfg).instructions
                  None => moving_protocol_copy().instructions
                }
              } else {
                "当前构建缺少经过核验的 Science 来源，移图训练暂不可用。"
              },
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else if crowding_direction_requested {
          [
            @html.p(
              if training_page {
                match training_config {
                  Some(cfg) => protocol_copy_for_config(cfg).instructions
                  None => crowding_direction_protocol_copy().instructions
                }
              } else {
                "当前构建缺少经过核验的 Science 来源，拥挤方向识别暂不可用。"
              },
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else if crowding_requested {
          [
            @html.p(
              if training_page {
                match training_config {
                  Some(cfg) => protocol_copy_for_config(cfg).instructions
                  None => crowding_protocol_copy().instructions
                }
              } else {
                "当前构建缺少经过核验的 Science 来源，拥挤训练暂不可用。"
              },
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else if training_page {
          let slot = match storage {
            Some(store) => store.slot
            None => SessionA
          }
          let answer = match training_config {
            Some(cfg) => protocol_answer_for_config(cfg)
            None =>
              match storage {
                Some(store) =>
                  match store.mode {
                    ClearImage => clear_demo_protocol_copy().answer
                    MovingGabor => moving_protocol_copy().answer
                    Crowding => crowding_protocol_copy().answer
                    CrowdingDirection =>
                      crowding_direction_protocol_copy().answer
                    Triplet(protocol) => protocol_answer_for_triplet(protocol)
                    _ => single_protocol_copy().answer
                  }
                None => single_protocol_copy().answer
              }
          }
          let task_name = match storage {
            Some(store) => store.mode.label()
            None => "单图检测"
          }
          let mode = match storage {
            Some(store) => store.mode
            None => SingleTarget
          }
          [
            training_task_card_wired(
              task_name,
              slot,
              session.trial,
              session.phase(),
              answer,
              adjust,
              session.storage_blocked,
              mode,
              training_config,
            ),
          ]
        } else if source_pending {
          [
            @html.p(
              "当前构建缺少经过核验的 Science 来源，训练入口暂不可用。",
            ),
          ]
        } else if triplet is Some(protocol) {
          [
            ..triplet_instructions(protocol),
            @html.p(
              "三图渲染需要支持多目标局部帧的 Science 版本。此构建可使用单图训练。",
            ),
            @html.a(href="./", escape=true, "返回协议预览"),
          ]
        } else {
          [
            @html.p(
              "切换任务，比较两次呈现的差别。条纹圆点标出刺激位置。示意图未经校准，不计时、不记录作答。",
            ),
            @html.div(class="options", [
              @html.button(
                disabled=s.protocol == Detection,
                on_click=emit(Select(Detection)),
                "单目标检测",
              ),
              @html.button(
                disabled=s.protocol == Masking,
                on_click=emit(Select(Masking)),
                "侧向掩蔽",
              ),
            ]),
            @html.section([interval(s, first=true), interval(s, first=false)]),
            @html.button(on_click=emit(Swap), "交换时段顺序"),
            first_visit_guide(),
          ]
        },
        training_links(
          slot=match storage {
            Some(store) => store.slot
            None => SessionA
          },
          current=match storage {
            Some(store) => store.mode
            None => SingleTarget
          },
        ),
        ..match training_config {
          Some(cfg) =>
            [
              training_config_panel(
                cfg,
                match storage {
                  Some(store) => store.slot
                  None => SessionA
                },
                notice=config_notice,
              ),
            ]
          None => []
        },
        ..storage_feedback(session, dispatch),
        ..match session.storage {
          Some(storage) =>
            [
              @html.p(
                id="trial-session",
                if storage.mode == ClearFullImage {
                  "清晰图像实验 · 会话 " +
                  storage.slot.name() +
                  " · " +
                  storage.frequency_cpd.unwrap_or(0.0).to_string() +
                  " cpd"
                } else if storage.mode == MovingGabor {
                  "移图训练 · 会话 " +
                  storage.slot.name() +
                  " · " +
                  storage.frequency_cpd.unwrap_or(6.0).to_string() +
                  " cpd"
                } else if storage.mode == Crowding {
                  let grid = match training_config {
                    Some(cfg) => cfg.stimulus.grid_n
                    None => 5
                  }
                  "拥挤训练 · 会话 " +
                  storage.slot.name() +
                  " · " +
                  grid.to_string() +
                  "×" +
                  grid.to_string() +
                  " E"
                } else if storage.mode == CrowdingDirection {
                  let grid = match training_config {
                    Some(cfg) => cfg.stimulus.grid_n
                    None => 5
                  }
                  "拥挤方向识别 · 会话 " +
                  storage.slot.name() +
                  " · " +
                  grid.to_string() +
                  "×" +
                  grid.to_string() +
                  " E"
                } else if storage.mode.triplet() is Some(protocol) {
                  protocol.label() +
                  " · 会话 " +
                  storage.slot.name() +
                  " · " +
                  storage.frequency_cpd.unwrap_or(6.0).to_string() +
                  " cpd"
                } else if storage.frequency_cpd is Some(cpd) {
                  (if clear_ready {
                    "清晰图像演示"
                  } else {
                    "单图训练"
                  }) +
                  " · 会话 " +
                  storage.slot.name() +
                  " · \{cpd} cpd"
                } else {
                  "恢复预演 · 会话 " + storage.slot.name()
                },
              ),
              @html.div(class="tools", [
                // A new document must read the selected slot and recalibrate.
                @html.a(
                  href=storage.mode.href(SessionA),
                  escape=true,
                  "会话 a",
                ),
                @html.a(
                  href=storage.mode.href(SessionB),
                  escape=true,
                  "会话 b",
                ),
              ]),
              ..if has_legacy {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) + "&history=legacy",
                    escape=true,
                    "查看旧会话",
                  ),
                ]
              } else {
                []
              },
              ..if has_legacy_020 {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) +
                      "&history=registry-020",
                    escape=true,
                    "查看 0.2.0 旧会话",
                  ),
                ]
              } else {
                []
              },
              ..if has_legacy_030 {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) +
                      "&history=registry-030",
                    escape=true,
                    "查看 0.3.0 旧会话",
                  ),
                ]
              } else {
                []
              },
              ..if has_legacy_040 {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) +
                      "&history=registry-040",
                    escape=true,
                    "查看 0.4.0 旧会话",
                  ),
                ]
              } else {
                []
              },
              ..if has_legacy_050 {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) +
                      "&history=registry-050",
                    escape=true,
                    "查看 0.5.0 旧会话",
                  ),
                ]
              } else {
                []
              },
              ..if has_legacy_single_source {
                [
                  @html.a(
                    href=storage.mode.href(storage.slot) +
                      "&history=triplet-source",
                    escape=true,
                    "查看旧源码单图会话",
                  ),
                ]
              } else {
                []
              },
              ..if session.pending_save is None &&
                session.trial.can_stop() &&
                !session.storage_blocked {
                [stop_control(dispatch)]
              } else {
                []
              },
              session_history(
                session.trial,
                dispatch,
                phase=session.phase(),
                storage_blocked=session.storage_blocked,
                storage_notice=session.storage_notice,
                blocked_raw=session.base_raw,
              ),
            ]
          None => []
        },
        site_footer(),
      ],
    )
  })
}

///|
extern "js" fn query_value(name : String) -> String =
  #| name => new URLSearchParams(location.search).get(name) ?? ''

///|
fn main {
  @rabbita.new(() => {
    if query_value("view") == "history" {
      return history_page()
    }
    let slot = if query_value("session") == "b" { SessionB } else { SessionA }
    let history = query_value("history")
    let legacy = history == "legacy"
    let mode = query_value("mode")
    if query_value("configure") == "1" && history.is_empty() {
      match ExperimentKind::from_query(mode, query_value("protocol")) {
        Some(kind) => return experiment_config_page(kind, slot)
        None => ()
      }
    }
    if mode == "backup" {
      return backup_page()
    }
    let mut config_notice = ""
    let training = match mode {
      "single" => {
        if legacy {
          return legacy_history(single_storage(slot, single_legacy_build))
        }
        if history == "triplet-source" {
          return legacy_history(single_storage(slot, triplet_legacy_build))
        }
        if history == "registry-020" {
          return legacy_history(single_storage(slot, science_020_build))
        }
        if history == "registry-030" {
          return legacy_history(single_storage(slot, science_030_build))
        }
        if history == "registry-040" {
          return legacy_history(single_storage(slot, science_040_build))
        }
        if history == "registry-050" {
          return legacy_history(single_storage(slot, science_050_build))
        }
        guard installed_science() is Some(build) else {
          return lab(source_pending=true)
        }
        let (config, notice) = resolve_config_for_training(Single, slot)
        config_notice = notice.unwrap_or("")
        Some(single_training(slot, build, config~))
      }
      "clear-full" => {
        if history == "registry-050" {
          return legacy_history({
            ..single_storage(slot, science_050_build),
            mode: ClearFullImage,
          })
        }
        let (config, notice) = resolve_config_for_training(ClearFull, slot)
        config_notice = notice.unwrap_or("")
        let training = clear_full_training(slot, config~)
        return lab(training?, clear_full_requested=true, config_notice~)
      }
      "clear" => {
        if legacy {
          return legacy_history({
            ..single_storage(slot, training_source_build),
            mode: ClearImage,
          })
        }
        if history == "registry-020" {
          return legacy_history({
            ..single_storage(slot, science_020_build),
            mode: ClearImage,
          })
        }
        if history == "registry-030" {
          return legacy_history({
            ..single_storage(slot, science_030_build),
            mode: ClearImage,
          })
        }
        if history == "registry-040" {
          return legacy_history({
            ..single_storage(slot, science_040_build),
            mode: ClearImage,
          })
        }
        if history == "registry-050" {
          return legacy_history({
            ..single_storage(slot, science_050_build),
            mode: ClearImage,
          })
        }
        let training = clear_training(slot)
        return lab(training?, clear_requested=true)
      }
      "triplet" => {
        let protocol = match query_value("protocol") {
          "spacing" => FlankerSpacing
          "control" => UnflankedControl
          "contrast" | "" => CenterContrast
          "spacing-full" => FlankerSpacingFull
          "control-full" => UnflankedControlFull
          "contrast-full" => CenterContrastFull
          _ => return lab()
        }
        if legacy {
          return legacy_history(triplet_storage(protocol, slot))
        }
        if history == "registry-020" {
          return legacy_history(
            triplet_storage(protocol, slot, build=science_020_build),
          )
        }
        if history == "registry-030" {
          return legacy_history(
            triplet_storage(protocol, slot, build=science_030_build),
          )
        }
        if history == "registry-040" {
          return legacy_history(
            triplet_storage(protocol, slot, build=science_040_build),
          )
        }
        if history == "registry-050" {
          return legacy_history(
            triplet_storage(protocol, slot, build=science_050_build),
          )
        }
        let config = if protocol.is_full() {
          let (cfg, notice) = resolve_config_for_training(
            triplet_protocol_kind(protocol),
            slot,
          )
          config_notice = notice.unwrap_or("")
          Some(cfg)
        } else {
          None
        }
        let training = triplet_renderer().bind(renderer => {
          triplet_science().map(build => {
            match config {
              Some(cfg) =>
                triplet_training(protocol, slot, renderer, build, config=cfg)
              None => triplet_training(protocol, slot, renderer, build)
            }
          })
        })
        return lab(
          training?,
          triplet=protocol,
          source_pending=triplet_science() is None,
          config_notice~,
        )
      }
      "moving" => {
        if history == "registry-040" {
          return legacy_history(moving_storage(slot, science_040_build))
        }
        if history == "registry-050" {
          return legacy_history(moving_storage(slot, science_050_build))
        }
        guard installed_science() is Some(build) else {
          return lab(source_pending=true, moving_requested=true)
        }
        let (config, notice) = resolve_config_for_training(Moving, slot)
        return lab(
          training=moving_training(slot, build, config~),
          moving_requested=true,
          config_notice=notice.unwrap_or(""),
        )
      }
      "crowding" => {
        if history == "registry-040" {
          return legacy_history(crowding_storage(slot, science_040_build))
        }
        if history == "registry-050" {
          return legacy_history(crowding_storage(slot, science_050_build))
        }
        guard installed_science() is Some(build) else {
          return lab(source_pending=true, crowding_requested=true)
        }
        let (config, notice) = resolve_config_for_training(Crowding, slot)
        return lab(
          training=crowding_training(slot, build, config~),
          crowding_requested=true,
          config_notice=notice.unwrap_or(""),
        )
      }
      "crowding-direction" => {
        if history == "registry-050" {
          return legacy_history(
            crowding_direction_storage(slot, science_050_build),
          )
        }
        guard installed_science() is Some(build) else {
          return lab(source_pending=true, crowding_direction_requested=true)
        }
        let (config, notice) = resolve_config_for_training(
          CrowdingDirection,
          slot,
        )
        return lab(
          training=crowding_direction_training(slot, build, config~),
          crowding_direction_requested=true,
          config_notice=notice.unwrap_or(""),
        )
      }
      _ => None
    }
    lab(training?, config_notice~)
  }).mount("app")
}
