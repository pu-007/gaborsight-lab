///|
fn home_nav_links(on_home : Bool) -> Array[@rabbita.Html] {
  let modes_href = if on_home { "#modes" } else { "./#modes" }
  let links : Array[@rabbita.Html] = [
    @html.a(href=modes_href, class="gs-nav-link", escape=true, "实验大厅"),
    @html.a(
      href="?view=history",
      class="gs-nav-link",
      escape=true,
      "历史记录",
    ),
    @html.a(
      href="?mode=backup",
      class="gs-nav-link",
      escape=true,
      "备份与恢复",
    ),
  ]
  if home_gallery_ready {
    links.push(
      @html.a(
        href=home_gallery_href,
        class="gs-nav-link",
        escape=true,
        "视觉画廊",
      ),
    )
  } else {
    links.push(
      @html.span(
        class="gs-nav-link gs-nav-pending",
        title="视觉画廊整合后开放",
        attrs=@html.Attrs::build().aria_disabled("true"),
        "视觉画廊",
      ),
    )
  }
  links.push(
    @html.a(href=lab_docs_url, class="gs-nav-link", escape=true, "使用说明"),
  )
  links.push(
    @html.a(href=lab_repository_url, class="gs-nav-link", escape=true, "GitHub"),
  )
  links
}

///|
fn home_site_header(
  on_home : Bool,
  show_calibrate : Bool,
  calibrate : @cmd.Emit[CalibrationMsg],
) -> @rabbita.Html {
  @html.header(class="gs-site-header", [
    @html.a(href="./", class="gs-brand", escape=true, [
      @html.span(
        class="gs-brand-mark",
        attrs=@html.Attrs::build().aria_hidden("true"),
        "",
      ),
      @html.strong("GaborSight Lab"),
      @html.span(class="gs-brand-sub", "视觉心理物理实验平台"),
    ]),
    @html.div(
      class="gs-header-right",
      [
        @html.details(class="gs-nav-menu", [
          @html.summary("导航菜单"),
          @html.nav(
            class="gs-nav gs-nav-mobile",
            attrs=@html.Attrs::build().aria_label("移动导航"),
            home_nav_links(on_home),
          ),
        ]),
        @html.nav(
          class="gs-nav gs-nav-desktop",
          attrs=@html.Attrs::build().aria_label("主导航"),
          home_nav_links(on_home),
        ),
        ..if show_calibrate {
          [
            @html.button(
              id="enter",
              class="primary gs-header-action",
              on_click=calibrate(Request(true)),
              "全屏校准",
            ),
          ]
        } else {
          []
        },
      ],
    ),
  ])
}

///|
fn home_preview(
  state : Preview,
  emit : @cmd.Emit[Msg],
  calibrate : @cmd.Emit[CalibrationMsg],
) -> @rabbita.Html {
  let detection = state.protocol == Detection
  let masking = state.protocol == Masking
  @html.section(class="gs-preview", [
    @html.div(class="gs-preview-head", [
      @html.h2("实验原理预览"),
      @html.span(class="gs-tag", "示意 · 不计时 · 不保存"),
    ]),
    @html.div(class="gs-preview-controls", [
      @html.div(
        class="options gs-segments",
        attrs=@html.Attrs::build().role("group").aria_label("预览任务"),
        [
          @html.button(
            class=if detection { "gs-segment selected" } else { "gs-segment" },
            attrs=@html.Attrs::build().aria_pressed(detection.to_string()),
            disabled=detection,
            on_click=emit(Select(Detection)),
            [
              @html.span("单目标检测"),
              ..if detection {
                [@html.span(class="gs-selected-mark", "当前")]
              } else {
                []
              },
            ],
          ),
          @html.button(
            class=if masking { "gs-segment selected" } else { "gs-segment" },
            attrs=@html.Attrs::build().aria_pressed(masking.to_string()),
            disabled=masking,
            on_click=emit(Select(Masking)),
            [
              @html.span("侧向掩蔽"),
              ..if masking {
                [@html.span(class="gs-selected-mark", "当前")]
              } else {
                []
              },
            ],
          ),
        ],
      ),
      @html.button(class="gs-swap", on_click=emit(Swap), "交换时段顺序"),
    ]),
    @html.div(class="gs-preview-fields", [
      interval(state, first=true),
      interval(state, first=false),
    ]),
    @html.div(class="gs-preview-foot", [
      @html.button(
        id="enter",
        class="gs-btn gs-btn-outline gs-btn-small",
        on_click=calibrate(Request(true)),
        "全屏校准",
      ),
      @html.p(
        "预览帮助理解两时段任务，正式实验前必须完成全屏校准。",
      ),
    ]),
  ])
}

///|
fn home_hero(
  state : Preview,
  emit : @cmd.Emit[Msg],
  calibrate : @cmd.Emit[CalibrationMsg],
) -> @rabbita.Html {
  @html.section(class="gs-hero", [
    @html.div(class="gs-hero-copy", [
      @html.small(class="gs-eyebrow", "VISUAL PSYCHOPHYSICS · MOONBIT"),
      @html.h1("探索视觉感知"),
      @html.p(
        class="gs-subtitle",
        "基于 MoonBit 的视觉心理物理实验平台",
      ),
      @html.p(
        class="gs-lede",
        "通过 Gabor 与 Tumbling E 视觉辨别任务，体验对比敏感度、侧向掩蔽与拥挤效应。校准屏幕后开始，记录仅保存在本机。",
      ),
      @html.div(class="gs-hero-actions", [
        @html.a(
          href="?mode=single&session=a",
          class="gs-btn gs-btn-primary",
          escape=true,
          "开始快速体验",
        ),
        @html.a(
          href="#modes",
          class="gs-btn gs-btn-secondary",
          escape=true,
          "浏览实验模式",
        ),
      ]),
      @html.p(class="gs-hero-note", [
        @html.span("5 种实验模式"),
        @html.span("全屏校准"),
        @html.span("数据仅存本地"),
      ]),
    ]),
    home_preview(state, emit, calibrate),
  ])
}

///|
fn home_step(num : String, title : String, body : String) -> @rabbita.Html {
  @html.li(class="gs-step", [
    @html.span(class="gs-step-num", num),
    @html.div([@html.h3(title), @html.p(body)]),
  ])
}

///|
fn home_guide() -> @rabbita.Html {
  @html.section(class="first-visit gs-guide", [
    @html.div(class="gs-section-head", [
      @html.small(class="gs-kicker", "开始之前"),
      @html.h2("第一次使用？"),
      @html.p(
        "三步完成一次实验。先了解任务，再校准屏幕，最后作答并查看结果。",
      ),
    ]),
    @html.ol(class="gs-steps", [
      home_step(
        "01", "选择实验", "从实验大厅选择一种模式。首次使用建议从单图检测开始，熟悉两时段作答。",
      ),
      home_step(
        "02", "校准屏幕", "全屏对齐 85.60 mm 参考卡并填写观看距离。换屏、调整缩放或移动座位后重新校准。",
      ),
      home_step(
        "03", "完成作答并查看结果", "提示出现后按 1 / 2 或方向键作答。结束后可在历史记录查看趋势并导出记录。",
      ),
    ]),
    @html.p(
      class="gs-safety",
      "本应用用于视觉心理物理实验与探索，不是医学诊断、视力检查或治疗建议，也不声明训练疗效。如感不适请立即停止。",
    ),
    @html.p(
      class="gs-privacy",
      "训练与校准记录只保存在当前浏览器本地，应用不会主动上传。请用备份与恢复迁移记录；静态托管方访问日志与同源存储边界见页脚。",
    ),
    @html.details(class="gs-detail", [
      @html.summary("五种模式与快速演示 / 完整实验的区别"),
      @html.ul([
        @html.li(
          "单图检测：两时段中选择出现 Gabor 的时段；阈值为 Michelson 对比度。",
        ),
        @html.li(
          "三图侧向掩蔽：两时段都有侧翼，选择中心目标出现的时段；含四题演示、完整中心对比度、固定对比度调间距（探索性）与无侧翼对照。",
        ),
        @html.li(
          "清晰图像：选择两个同几何 Gabor 中对比度更高的时段；演示四题，完整实验使用相对增量 Δ。",
        ),
        @html.li(
          "移图：单时段判断中心 Gabor 相对两侧参考的偏移方向（度）。",
        ),
        @html.li(
          "拥挤与方向识别：判断 5×5 Tumbling E 阵列中心是否有 E，或单独判断中心 E 开口方向。",
        ),
      ]),
      @html.p(
        "快速演示 / 四题演示：固定短规则或配置页「快速演示」预设（最多 4 次有效作答），用于熟悉流程，可能没有阈值估计，不用于可靠测量。标准练习为默认短阶梯；完整流程使用更多有效作答和反转（探索性，不提供置信区间或临床结论）。",
      ),
    ]),
    @html.details(class="gs-detail", [
      @html.summary("为什么需要校准？"),
      @html.p(
        "屏幕尺寸、缩放和观看距离会改变条纹的视角。校准记录卡宽与视距，确保同一条件在不同显示设备上仍能按角度呈现；显示条件变化后应重新校准。",
      ),
    ]),
    @html.details(class="gs-detail", [
      @html.summary("设备要求与数据边界"),
      @html.p(
        "建议使用桌面电脑、全屏和稳定的显示环境；无头测试不代表真实显示器或临床测量。记录仅存于当前浏览器 localStorage，不收集真实身份信息；同一 github.io 账号下的项目共享源。",
      ),
    ]),
    @html.div(class="gs-guide-links", [
      @html.a(href="?view=history", escape=true, "查看历史与趋势"),
      @html.span(" · ", attrs=@html.Attrs::build().aria_hidden("true")),
      @html.a(href="?mode=backup", escape=true, "备份与恢复"),
      @html.span(" · ", attrs=@html.Attrs::build().aria_hidden("true")),
      @html.a(href=lab_docs_url, escape=true, "使用说明（GitHub）"),
    ]),
  ])
}

///|
fn home_mini_interval(
  label : String,
  children : Array[@rabbita.Html],
) -> @rabbita.Html {
  @html.div(class="gs-mini", [
    @html.span(class="gs-mini-label", label),
    @html.div(class="gs-mini-field", children),
  ])
}

///|
fn home_gabor(class : String) -> @rabbita.Html {
  @html.span(class="gs-gabor " + class, "")
}

///|
fn home_visual_single() -> @rabbita.Html {
  @html.div(class="gs-pair", [
    home_mini_interval("时段 1", [home_gabor("")]),
    home_mini_interval("时段 2", []),
  ])
}

///|
fn home_visual_triplet() -> @rabbita.Html {
  @html.div(class="gs-pair", [
    home_mini_interval("时段 1", [
      home_gabor("gs-gabor-small"),
      @html.span(class="gs-slot-empty", ""),
      home_gabor("gs-gabor-small"),
    ]),
    home_mini_interval("时段 2", [
      home_gabor("gs-gabor-small"),
      home_gabor("gs-gabor-small"),
      home_gabor("gs-gabor-small"),
    ]),
  ])
}

///|
fn home_visual_clear() -> @rabbita.Html {
  @html.div(class="gs-pair", [
    home_mini_interval("时段 1", [home_gabor("gs-gabor-faint")]),
    home_mini_interval("时段 2", [home_gabor("")]),
  ])
}

///|
fn home_visual_moving() -> @rabbita.Html {
  @html.div(class="gs-pair gs-pair-single", [
    home_mini_interval("单时段", [
      home_gabor("gs-gabor-small"),
      home_gabor("gs-gabor-small gs-gabor-shift"),
      home_gabor("gs-gabor-small"),
    ]),
    @html.div(class="gs-direction-schematic", [
      @html.span(class="gs-axis-arrow", "←"),
      @html.span(class="gs-axis-arrow", "→"),
    ]),
  ])
}

///|
fn home_e_grid(center_present : Bool) -> @rabbita.Html {
  let cells : Array[@rabbita.Html] = []
  for index in 0..<25 {
    let center = index == 12
    let cls = if center && center_present {
      "gs-e gs-e-target"
    } else if center {
      "gs-e gs-e-gap"
    } else {
      "gs-e"
    }
    cells.push(
      @html.span(class=cls, if center && !center_present { "" } else { "E" }),
    )
  }
  @html.div(class="gs-e-grid", cells)
}

///|
fn home_visual_crowding() -> @rabbita.Html {
  @html.div(class="gs-pair", [
    home_mini_interval("时段 1", [home_e_grid(false)]),
    home_mini_interval("时段 2", [home_e_grid(true)]),
  ])
}

///|
fn home_card_actions(children : Array[@rabbita.Html]) -> @rabbita.Html {
  @html.div(class="gs-card-actions", children)
}

///|
fn home_primary_link(
  href : String,
  label : String,
  compact~ : Bool = false,
) -> @rabbita.Html {
  @html.a(
    href~,
    class=if compact {
      "gs-btn gs-btn-primary gs-btn-compact"
    } else {
      "gs-btn gs-btn-primary"
    },
    escape=true,
    label,
  )
}

///|
fn home_secondary_link(
  href : String,
  label : String,
  compact~ : Bool = false,
) -> @rabbita.Html {
  @html.a(
    href~,
    class=if compact {
      "gs-btn gs-btn-secondary gs-btn-compact"
    } else {
      "gs-btn gs-btn-secondary"
    },
    escape=true,
    label,
  )
}

///|
fn home_mode_card(
  index : String,
  kind : String,
  kicker : String,
  title : String,
  description : String,
  visual : @rabbita.Html,
  body : Array[@rabbita.Html],
) -> @rabbita.Html {
  @html.article(class="gs-mode-card gs-card-" + kind, [
    @html.div(class="gs-card-head", [
      @html.span(class="gs-card-index", index),
      @html.span(class="gs-card-kicker", kicker),
    ]),
    @html.div(
      class="gs-card-visual",
      attrs=@html.Attrs::build().aria_hidden("true"),
      [visual],
    ),
    @html.h3(title),
    @html.p(class="gs-card-desc", description),
    @html.div(class="gs-card-body", body),
  ])
}

///|
fn home_protocol_link_row(entries : Array[HomeEntry]) -> @rabbita.Html {
  @html.li(class="gs-protocol-row", [
    @html.div(
      class="gs-protocol-links",
      [
        ..entries.map(entry => {
          let cls = if entry.label.has_prefix("实验配置") {
            "gs-link gs-config-link"
          } else {
            "gs-link gs-protocol-link"
          }
          @html.a(href=entry.href, class=cls, escape=true, entry.label)
        }),
      ],
    ),
  ])
}

///|
fn home_mode_single() -> @rabbita.Html {
  home_mode_card(
    "01",
    "single",
    "2AFC · 两时段",
    "单图检测",
    "两个时段交替呈现，判断哪一段出现了中心 Gabor 目标。",
    home_visual_single(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::SingleTarget.href(SessionA),
          "进入单图训练",
          compact=true,
        ),
        @html.a(
          href=ExperimentKind::Single.config_href(SessionA),
          class="gs-link gs-config-link",
          escape=true,
          "实验配置 · 单图检测",
        ),
      ]),
    ],
  )
}

///|
fn home_mode_triplet() -> @rabbita.Html {
  let rows : Array[@rabbita.Html] = []
  for entries in home_triplet_protocol_rows() {
    rows.push(home_protocol_link_row(entries))
  }
  home_mode_card(
    "02",
    "triplet",
    "2AFC · 侧向掩蔽",
    "三图实验",
    "两时段都有一对侧翼，判断哪一段在两翼正中多出中心目标。",
    home_visual_triplet(),
    [
      home_card_actions([
        home_primary_link(
          CenterContrastFull.href(SessionA),
          "开始三图实验",
          compact=true,
        ),
        @html.a(
          href=CenterContrast.href(SessionA),
          class="gs-link gs-config-link",
          escape=true,
          CenterContrast.label(),
        ),
      ]),
      @html.details(class="gs-protocols", [
        @html.summary("演示与完整协议（3 组）"),
        @html.p(
          class="gs-protocol-note",
          "演示为固定四题流程；完整实验使用独立协议 ID 与自适应阶梯。「固定对比度调间距」为探索性估计。",
        ),
        @html.ul(class="gs-protocol-list", rows),
      ]),
    ],
  )
}

///|
fn home_mode_clear() -> @rabbita.Html {
  home_mode_card(
    "03",
    "clear",
    "2AFC · 相对对比度",
    "清晰图像",
    "两个时段呈现同几何 Gabor，判断哪一段的对比度更高。",
    home_visual_clear(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::ClearFullImage.href(SessionA),
          "进入清晰图像实验",
          compact=true,
        ),
        home_secondary_link(
          TrainingMode::ClearImage.href(SessionA),
          "进入清晰图像演示",
          compact=true,
        ),
      ]),
      @html.details(class="gs-protocols", [
        @html.summary("实验配置"),
        @html.div(class="gs-protocol-links", [
          @html.a(
            href=ExperimentKind::ClearFull.config_href(SessionA),
            class="gs-link gs-config-link",
            escape=true,
            "实验配置 · 清晰图像实验",
          ),
        ]),
      ]),
    ],
  )
}

///|
fn home_mode_moving() -> @rabbita.Html {
  home_mode_card(
    "04",
    "moving",
    "1AFC · 四方向",
    "移图实验",
    "单时段呈现三个 Gabor，判断中心相对两侧参考向左、右、上或下偏移。",
    home_visual_moving(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::MovingGabor.href(SessionA),
          "进入移图训练",
          compact=true,
        ),
      ]),
      @html.details(class="gs-protocols", [
        @html.summary("实验配置"),
        @html.div(class="gs-protocol-links", [
          @html.a(
            href=ExperimentKind::Moving.config_href(SessionA),
            class="gs-link gs-config-link",
            escape=true,
            "实验配置 · 移图训练",
          ),
        ]),
      ]),
    ],
  )
}

///|
fn home_mode_crowding() -> @rabbita.Html {
  home_mode_card(
    "05",
    "crowding",
    "2AFC / 4AFC · 拥挤",
    "拥挤实验",
    "观察 5×5 Tumbling E 阵列，判断中心格是否存在 E，或识别中心 E 的开口方向。",
    home_visual_crowding(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::Crowding.href(SessionA),
          "进入拥挤训练",
          compact=true,
        ),
        home_secondary_link(
          TrainingMode::CrowdingDirection.href(SessionA),
          "进入拥挤方向识别",
          compact=true,
        ),
      ]),
      @html.p(
        class="gs-card-note",
        "中心存在性为两时段判断；开口方向识别使用独立 4AFC 协议与存储。",
      ),
      @html.details(class="gs-protocols", [
        @html.summary("实验配置"),
        @html.div(class="gs-protocol-links", [
          @html.a(
            href=ExperimentKind::Crowding.config_href(SessionA),
            class="gs-link gs-config-link",
            escape=true,
            "实验配置 · " + ExperimentKind::Crowding.label(),
          ),
          @html.a(
            href=ExperimentKind::CrowdingDirection.config_href(SessionA),
            class="gs-link gs-config-link",
            escape=true,
            "实验配置 · 拥挤方向识别",
          ),
        ]),
      ]),
    ],
  )
}

///|
fn home_modes() -> @rabbita.Html {
  @html.section(id="modes", class="gs-modes", [
    @html.div(class="gs-section-head", [
      @html.small(class="gs-kicker", "实验大厅"),
      @html.h2("五种实验模式"),
      @html.p(
        "从简短演示了解任务，或进入完整自适应实验。每种模式都从全屏校准开始，可随时停止。",
      ),
    ]),
    @html.div(class="gs-mode-grid", [
      home_mode_single(),
      home_mode_triplet(),
      home_mode_clear(),
      home_mode_moving(),
      home_mode_crowding(),
    ]),
  ])
}

///|
fn home_explore_item(
  href : String,
  title : String,
  description : String,
  tag : String,
) -> @rabbita.Html {
  @html.a(href~, class="gs-explore-item", escape=true, [
    @html.span(class="gs-explore-tag", tag),
    @html.span(class="gs-explore-title", title),
    @html.span(class="gs-explore-desc", description),
    @html.span(
      class="gs-explore-arrow",
      attrs=@html.Attrs::build().aria_hidden("true"),
      "↗",
    ),
  ])
}

///|
fn home_explore() -> @rabbita.Html {
  let gallery_item = if home_gallery_ready {
    home_explore_item(
      home_gallery_href, "视觉设计与品牌画廊", "Gabor 刺激图版、界面视觉语言与项目图形素材。",
      "GALLERY",
    )
  } else {
    @html.div(class="gs-explore-item gs-explore-pending", [
      @html.span(class="gs-explore-tag", "GALLERY"),
      @html.span(class="gs-explore-title", "视觉设计与品牌画廊"),
      @html.span(
        class="gs-explore-desc",
        "Gabor 刺激图版、界面视觉语言与项目图形素材。",
      ),
      @html.span(class="gs-explore-status", "整合后开放"),
    ])
  }
  @html.section(
    class="gs-explore",
    attrs=@html.Attrs::build().aria_label("项目探索"),
    [
      @html.div(class="gs-section-head", [
        @html.small(class="gs-kicker", "项目探索"),
        @html.h2("继续探索 GaborSight"),
      ]),
      @html.div(class="gs-explore-grid", [
        home_explore_item(
          home_science_url, "Science 科学计算库", "刺激生成、阶梯会话、模拟观察者与心理物理拟合的 MoonBit 库。",
          "SCIENCE",
        ),
        gallery_item,
        home_explore_item(
          home_story_url, "项目故事与开发过程", "项目演进、设计取舍、失败样本与可复验的工程记录。",
          "STORY",
        ),
      ]),
    ],
  )
}

///|
fn home_sections(
  state : Preview,
  emit : @cmd.Emit[Msg],
  calibrate : @cmd.Emit[CalibrationMsg],
) -> Array[@rabbita.Html] {
  [
    home_hero(state, emit, calibrate),
    home_guide(),
    home_modes(),
    home_explore(),
  ]
}
