///|
/// Installed once per page by the shared header view. Handles menu closing
/// (Escape restores focus, outside click, link activation) and places focus on
/// the target heading for in-page jumps. Kept in the home view so main.mbt's
/// `home_site_header` mounting call stays unchanged.
extern "js" fn install_home_nav_behavior() =
  #| () => {
  #|   if (typeof window === 'undefined' || window.__gsHeaderNavFix) return;
  #|   window.__gsHeaderNavFix = true;
  #|   const menu = () => document.querySelector('.gs-nav-menu');
  #|   const summaryOf = m => m ? m.querySelector('summary') : null;
  #|   const closeMenu = restore => {
  #|     const m = menu();
  #|     if (!m || !m.hasAttribute('open')) return false;
  #|     m.removeAttribute('open');
  #|     if (restore) {
  #|       const s = summaryOf(m);
  #|       if (s) s.focus();
  #|     }
  #|     return true;
  #|   };
  #|   const focusHeading = id => {
  #|     if (!id) return;
  #|     const target = document.getElementById(id);
  #|     if (!target) return;
  #|     const heading = target.matches('h1,h2,h3') ? target : target.querySelector('h1,h2,h3');
  #|     const node = heading || target;
  #|     if (!node.hasAttribute('tabindex')) node.setAttribute('tabindex', '-1');
  #|     try { node.focus({ preventScroll: true }); } catch (_) { node.focus(); }
  #|   };
  #|   const focusHash = () => {
  #|     if (!location.hash || location.hash.length < 2) return;
  #|     let id = location.hash.slice(1);
  #|     try { id = decodeURIComponent(id); } catch (_) {}
  #|     const target = document.getElementById(id);
  #|     if (!target) return;
  #|     if (target.scrollIntoView) target.scrollIntoView({ block: 'start' });
  #|     focusHeading(id);
  #|   };
  #|   document.addEventListener('keydown', event => {
  #|     if (event.key !== 'Escape') return;
  #|     if (closeMenu(true)) event.preventDefault();
  #|   });
  #|   document.addEventListener('pointerdown', event => {
  #|     const m = menu();
  #|     if (m && m.hasAttribute('open') && !m.contains(event.target)) closeMenu(false);
  #|   }, true);
  #|   document.addEventListener('click', event => {
  #|     const anchor = event.target && event.target.closest ? event.target.closest('a[href]') : null;
  #|     if (!anchor) return;
  #|     const m = menu();
  #|     if (m && m.contains(anchor)) closeMenu(false);
  #|     const href = anchor.getAttribute('href') || '';
  #|     if (href.charAt(0) === '#' && href.length > 1) {
  #|       const id = href.slice(1);
  #|       setTimeout(() => focusHeading(id), 0);
  #|     }
  #|   }, true);
  #|   document.addEventListener('focusin', event => {
  #|     const m = menu();
  #|     if (!m || !m.hasAttribute('open')) return;
  #|     const target = event.target;
  #|     if (target && m.contains(target)) return;
  #|     closeMenu(false);
  #|   });
  #|   const placeTripletDetails = () => {
  #|     const grid = document.querySelector('.gs-mode-grid');
  #|     if (!grid) return;
  #|     const details = grid.querySelector('.gs-triplet-details');
  #|     const clear = grid.querySelector('.gs-card-clear');
  #|     if (!details || !clear) return;
  #|     const narrow = window.matchMedia('(max-width: 1099px)').matches;
  #|     const misplaced = narrow
  #|       ? details.nextElementSibling !== clear
  #|       : details.previousElementSibling !== clear;
  #|     if (!misplaced) return;
  #|     const active = document.activeElement;
  #|     const keep = active && details.contains(active) ? active : null;
  #|     if (narrow) grid.insertBefore(details, clear);
  #|     else grid.insertBefore(details, clear.nextSibling);
  #|     if (keep && document.activeElement !== keep) {
  #|       try { keep.focus({ preventScroll: true }); } catch (_) { keep.focus(); }
  #|     }
  #|   };
  #|   const layoutQuery = window.matchMedia
  #|     ? window.matchMedia('(max-width: 1099px)') : null;
  #|   if (layoutQuery) {
  #|     if (layoutQuery.addEventListener) layoutQuery.addEventListener('change', placeTripletDetails);
  #|     else if (layoutQuery.addListener) layoutQuery.addListener(placeTripletDetails);
  #|   }
  #|   const gridObserver = new MutationObserver(() => {
  #|     if (document.querySelector('.gs-mode-grid')) placeTripletDetails();
  #|   });
  #|   gridObserver.observe(document.documentElement, { childList: true, subtree: true });
  #|   const initOrder = () => { placeTripletDetails(); };
  #|   if (document.readyState === 'complete') initOrder();
  #|   else {
  #|     document.addEventListener('DOMContentLoaded', initOrder);
  #|     window.addEventListener('load', initOrder);
  #|     setTimeout(initOrder, 0);
  #|   }
  #|   const onReady = () => {
  #|     if (location.hash && location.hash.length > 1) setTimeout(focusHash, 0);
  #|   };
  #|   if (document.readyState === 'complete') onReady();
  #|   else window.addEventListener('load', onReady);
  #| }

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
        "视觉科学画廊",
      ),
    )
  } else {
    links.push(
      @html.span(
        class="gs-nav-link gs-nav-pending",
        title="视觉科学画廊整合后开放",
        attrs=@html.Attrs::build().aria_disabled("true"),
        "视觉科学画廊",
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
  install_home_nav_behavior()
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
        "试用校准",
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
      @html.h1("探索视觉感知"),
      @html.p(
        class="gs-lede",
        "观察两个时段，找出有条纹的那一段。",
      ),
      @html.div(class="gs-hero-actions", [
        @html.a(
          href="?mode=single&session=a",
          class="gs-btn gs-btn-primary",
          escape=true,
          "进入单图练习",
        ),
        @html.a(
          href="#modes",
          class="gs-btn gs-btn-secondary",
          escape=true,
          "选其他模式",
        ),
      ]),
      @html.p(class="gs-hero-note", [
        @html.span("需全屏校准"),
        @html.span("记录仅存本地"),
        @html.span("如感不适请立即停止"),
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
        "三步完成一次实验：选模式、校准屏幕、作答并查看结果。",
      ),
    ]),
    @html.ol(class="gs-steps", [
      home_step("01", "选择实验", "从实验大厅选一种模式。"),
      home_step("02", "校准屏幕", "全屏对齐参考卡并填写视距。"),
      home_step(
        "03", "完成作答并查看结果", "按 1 / 2 或方向键作答，查看结果。",
      ),
    ]),
    @html.p(
      class="gs-safety",
      "本应用不是医学诊断、视力检查或治疗建议，也不声明训练疗效。如感不适请立即停止。",
    ),
    @html.p(
      class="gs-privacy",
      "训练与校准记录只保存在当前浏览器本地，应用不会主动上传；静态托管方日志边界见页脚。",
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
    @html.div(class="gs-direction-schematic gs-key-hints", [
      @html.div(class="gs-key-group", [
        @html.span(class="gs-key-label", "左/下"),
        @html.span(class="gs-keycap", "←"),
        @html.span(class="gs-keycap", "1"),
      ]),
      @html.div(class="gs-key-group", [
        @html.span(class="gs-key-label", "右/上"),
        @html.span(class="gs-keycap", "→"),
        @html.span(class="gs-keycap", "2"),
      ]),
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
fn home_config_link(
  href : String,
  label : String,
  aria : String,
) -> @rabbita.Html {
  @html.a(
    href~,
    class="gs-link gs-config-link",
    attrs=@html.Attrs::build().aria_label(aria),
    escape=true,
    label,
  )
}

///|
fn home_card_config(children : Array[@rabbita.Html]) -> @rabbita.Html {
  @html.div(class="gs-card-config", children)
}

///|
fn home_protocol_action(
  entry : HomeEntry,
  group : String,
  kind : String,
) -> @rabbita.Html {
  @html.a(
    href=entry.href,
    class="gs-link gs-protocol-action " + kind,
    attrs=@html.Attrs::build().aria_label(group + "：" + entry.label),
    escape=true,
    entry.label,
  )
}

///|
fn home_triplet_group(group : HomeTripletGroup) -> @rabbita.Html {
  @html.section(class="gs-protocol-group", [
    @html.h4(group.title),
    @html.p(class="gs-protocol-group-note", group.note),
    @html.div(class="gs-protocol-actions", [
      home_protocol_action(group.demo, group.title, "gs-protocol-link"),
      home_protocol_action(group.full, group.title, "gs-protocol-link"),
      home_protocol_action(group.config, group.title, "gs-config-link"),
    ]),
  ])
}

///|
fn home_triplet_details() -> @rabbita.Html {
  let groups : Array[@rabbita.Html] = []
  for group in home_triplet_protocol_groups() {
    groups.push(home_triplet_group(group))
  }
  @html.details(class="gs-protocols gs-triplet-details", [
    @html.summary("演示与完整协议（3 组）"),
    @html.div(class="gs-triplet-panel", [
      @html.p(
        class="gs-protocol-note",
        "演示 4 题为固定四题流程；完整实验使用独立协议与自适应阶梯。「侧翼间距」为探索性估计，不提供临床结论。",
      ),
      @html.div(class="gs-protocol-groups", groups),
    ]),
  ])
}

///|
fn home_mode_single() -> @rabbita.Html {
  home_mode_card(
    "01",
    "single",
    "2AFC · 两时段",
    "单图检测",
    "两时段交替呈现，判断哪段出现中心 Gabor。",
    home_visual_single(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::SingleTarget.href(SessionA),
          "进入单图训练",
          compact=true,
        ),
      ]),
      home_card_config([
        home_config_link(
          ExperimentKind::Single.config_href(SessionA),
          "配置 · 单图检测",
          "实验配置 · 单图检测",
        ),
      ]),
    ],
  )
}

///|
fn home_mode_triplet() -> @rabbita.Html {
  home_mode_card(
    "02",
    "triplet",
    "2AFC · 侧向掩蔽",
    "三图实验",
    "两段都有侧翼，判断哪段中央多了目标。",
    home_visual_triplet(),
    [
      home_card_actions([
        home_primary_link(
          CenterContrastFull.href(SessionA),
          "进入三图实验 · 中心对比度",
          compact=true,
        ),
      ]),
      home_card_config([
        home_config_link(
          ExperimentKind::TripletCenterContrast.config_href(SessionA),
          "配置 · 中心对比度",
          "实验配置 · 中心对比度（默认协议）",
        ),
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
    "两段同几何 Gabor，比哪段更清晰。",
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
      home_card_config([
        home_config_link(
          ExperimentKind::ClearFull.config_href(SessionA),
          "配置 · 清晰图像实验",
          "实验配置 · 清晰图像实验",
        ),
      ]),
    ],
  )
}

///|
fn home_mode_moving() -> @rabbita.Html {
  home_mode_card(
    "04",
    "moving",
    "单时段 · 两键判断 · 1AFC",
    "移图实验",
    "单时段三个 Gabor，判断中心向哪侧偏移。",
    home_visual_moving(),
    [
      home_card_actions([
        home_primary_link(
          TrainingMode::MovingGabor.href(SessionA),
          "进入移图训练",
          compact=true,
        ),
      ]),
      home_card_config([
        home_config_link(
          ExperimentKind::Moving.config_href(SessionA),
          "配置 · 移图训练",
          "实验配置 · 移图训练",
        ),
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
    "5×5 Tumbling E 阵列：找中心 E 或辨认开口方向。",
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
      home_card_config([
        home_config_link(
          ExperimentKind::Crowding.config_href(SessionA),
          "配置 · 中心存在性",
          "实验配置 · " + ExperimentKind::Crowding.label(),
        ),
        home_config_link(
          ExperimentKind::CrowdingDirection.config_href(SessionA),
          "配置 · 方向识别",
          "实验配置 · 拥挤方向识别",
        ),
      ]),
    ],
  )
}

///|
fn home_modes() -> @rabbita.Html {
  @html.section(id="modes", class="gs-modes", [
    @html.div(class="gs-section-head", [
      @html.small(class="gs-kicker", "实验大厅"),
      @html.h2(
        id="modes-title",
        attrs=@html.Attrs::build().attribute("tabindex", "-1"),
        "五种实验模式",
      ),
      @html.p(
        "从简短演示了解任务，或进入完整自适应实验。每种模式都从全屏校准开始，可随时停止。",
      ),
    ]),
    @html.div(class="gs-mode-grid", [
      home_mode_single(),
      home_mode_triplet(),
      home_mode_clear(),
      home_triplet_details(),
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
      home_gallery_href, "视觉科学画廊", "Gabor 刺激图版、界面视觉语言与项目图形素材。",
      "GALLERY",
    )
  } else {
    @html.div(class="gs-explore-item gs-explore-pending", [
      @html.span(class="gs-explore-tag", "GALLERY"),
      @html.span(class="gs-explore-title", "视觉科学画廊"),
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
