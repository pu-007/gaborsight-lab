///|
fn heading(can_download : Bool, action : @cmd.Cmd) -> @rabbita.Html {
  @html.div(class="heading", [
    @html.div([
      @html.h1("Gabor 跨平台复现"),
      @html.p(
        "用同一组参数生成条纹图，看看浏览器与 Native 的计算结果相差多少。",
      ),
    ]),
    @html.button(id="download", disabled=!can_download, on_click=action, [
      @svg.svg(width=18, height=18, view_box="0 0 20 20", [
        @svg.path(
          d="M10 2v11m-5-5 5 5 5-5M2 13v5h16v-5",
          fill="none",
          stroke="currentColor",
          stroke_width=2,
        ),
      ]),
      @html.text("下载 JSON"),
    ]),
  ])
}

///|
fn parameter_control(
  panel : Panel,
  param : Parameter,
  emit : @cmd.Emit[Msg],
) -> @rabbita.Html {
  let (id, label, suffix) = match param {
    Orientation => ("orientation", "方向 θ", "°")
    Frequency => ("frequency", "频率 (cpd)", "")
    Contrast => ("contrast", "对比度", "")
  }
  let choices : Array[Double] = []
  for sample in panel.reference.cases {
    let value = param.value(sample.params)
    if !choices.contains(value) {
      choices.push(value)
    }
  }
  choices.sort()
  let options = choices.map(value => {
    @html.option(
      value=value.to_string(),
      selected=value == param.value(panel.sample.params),
      "\{value}\{suffix}",
    )
  })
  @html.label([
    @html.text(label),
    @html.select(
      id~,
      on_change=emit.map(value => Choose(param, value)),
      options,
    ),
  ])
}

///|
fn controls(panel : Panel, emit : @cmd.Emit[Msg]) -> @rabbita.Html {
  let radios = backends.map(backend => {
    @html.label([
      @html.input(
        input_type=Radio,
        name="backend",
        value=backend.key(),
        checked=backend == panel.selected,
        on_change=emit.map(_ => Select(backend)),
      ),
      @html.span(backend.label()),
    ])
  })
  @html.div(
    class="controls",
    [
      @html.fieldset(id="backends", [
        @html.legend("本机后端"),
        @html.div(class="segments", radios),
      ]),
      ..parameters.map(param => parameter_control(panel, param, emit)),
    ],
  )
}

///|
fn figure(
  id : String,
  caption : @rabbita.Html,
  note : String,
  description : String,
  placeholder : String,
) -> @rabbita.Html {
  @html.figure([
    @html.figcaption([caption, @html.small(note)]),
    @html.div(class="frame", [
      @html.canvas(
        id~,
        hidden=!placeholder.is_empty(),
        attrs=@html.Attrs::build().aria_label(description),
        "",
      ),
      @html.span(placeholder),
    ]),
  ])
}

///|
fn summary(panel : Panel) -> @rabbita.Html {
  let outcome = panel.results[panel.selected]
  let text = match outcome {
    Measured(m) => {
      let count = panel.sample.pixels.length()
      let verdict = if m.different == 0 {
        "\{count} 个像素全部一致"
      } else {
        "\{m.different} / \{count} 像素不同"
      }
      "\{verdict} · 最大误差 \{m.max_error} 灰阶"
    }
    _ => outcome.reason()
  }
  let attrs = @html.Attrs::build()
    .role("status")
    .aria_atomic("true")
    .data_set("status", outcome.status())
    .data_set("different", outcome.differs().to_string())
  @html.p(id="summary", attrs~, "\{panel.selected.label()} · \{text}")
}

///|
fn board(panel : Panel, emit : @cmd.Emit[Msg]) -> @rabbita.Html {
  let outcome = panel.results[panel.selected]
  let sample = panel.sample
  let current = @html.span([
    @html.span(id="backend-label", panel.selected.label()),
    @html.text(" 实算"),
  ])
  @html.section(attrs=@html.Attrs::build().aria_label("逐像素对照"), [
    controls(panel, emit),
    @html.div(class="board", [
      @html.div(
        class="images",
        style=["--ratio: \{sample.width} / \{sample.height}"],
        [
          figure(
            "native",
            @html.text("Native 参考"),
            "构建时生成",
            "构建时由 Native 生成的灰度参考图",
            "",
          ),
          figure(
            "actual",
            current,
            "本机浏览器",
            "当前后端在本机生成的灰度图",
            if outcome is Measured(_) {
              ""
            } else {
              outcome.label()
            },
          ),
          figure(
            "diff",
            @html.text("绝对差异"),
            "越亮差异越大",
            "对应像素灰度差的绝对值放大 32 倍，黑色表示一致",
            if outcome is Measured(_) {
              ""
            } else {
              "暂无差异图"
            },
          ),
        ],
      ),
      @html.div(class="reading", [
        summary(panel),
        @html.p(class="legend", [
          @html.text("绝对差 × 32"),
          @html.span("0"),
          @html.i(attrs=@html.Attrs::build().aria_hidden("true"), ""),
          @html.text("≥ 8 灰阶"),
        ]),
      ]),
    ]),
    @html.div(class="notes", [
      @html.p(
        "θ 是明暗变化的方向，从水平向右逆时针计。0° 为竖纹，90° 为横纹。",
      ),
      @html.p(
        id="parameters",
        "\{sample.width} × \{sample.height} px · 相位 \{sample.params.phaseDeg}° · 每度 \{sample.params.ppd} 像素",
      ),
    ]),
  ])
}

///|
fn Outcome::differs(self : Outcome) -> Bool {
  self is Measured(m) && m.different > 0
}

///|
fn Outcome::label(self : Outcome) -> String {
  match self {
    Measured(_) => if self.differs() { "有差异" } else { "一致" }
    Pending => "计算中"
    Unavailable => "不支持"
    Failed(_) => "计算失败"
  }
}

///|
fn decimal(value : Double) -> String {
  if value > 0 && value < 0.001 {
    return "<0.001"
  }
  (@double.round(value * 1000) / 1000).to_string()
}

///|
fn result_row(panel : Panel, key : Backend) -> @rabbita.Html {
  let output = panel.results[key]
  let cells = match output {
    Measured(m) =>
      [
        m.different.to_string(),
        m.max_error.to_string(),
        decimal(m.rmse),
        decimal(m.elapsed_ms),
      ]
    _ => ["—", "—", "—", "—"]
  }
  let attrs = @html.Attrs::build()
    .data_set("backend", key.key())
    .data_set("status", output.status())
    .data_set("different", output.differs().to_string())
    .aria_current((panel.selected == key).to_string())
  @html.tr(
    attrs~,
    [
      @html.th(scope=Row, [
        @html.text(key.label()),
        @html.span(class="status", output.label()),
      ]),
      ..cells.map(value => @html.td(value)),
    ],
  )
}

///|
fn results_table(panel : Panel, emit : @cmd.Emit[Msg]) -> @rabbita.Html {
  let columns = [
    ("差异像素", "个"),
    ("最大误差", "灰阶"),
    ("RMSE", "灰阶"),
    ("耗时", "ms"),
  ]
  @html.section(attrs=@html.Attrs::build().aria_labelledby("results-title"), [
    @html.div(class="heading", [
      @html.h2(id="results-title", "三端与 Native 的差异"),
      @html.button(id="rerun", on_click=emit(Rerun), "重新计算"),
    ]),
    @html.table([
      @html.thead([
        @html.tr(
          [
            @html.th(scope=Col, "本机后端"),
            ..columns.map(col => {
              @html.th(scope=Col, [@html.text(col.0 + " "), @html.small(col.1)])
            }),
          ],
        ),
      ]),
      @html.tbody(id="results", backends.map(key => result_row(panel, key))),
    ]),
    @html.p(
      class="help",
      "误差按原始 8 位灰度值（0–255）计算。RMSE 是全部像素的均方根误差。耗时为预热后单次生成和读取像素的用时。",
    ),
    @html.p(
      class="help",
      "像素一致只说明计算结果相同，屏幕亮度和发光时序仍需实测。",
    ),
  ])
}

///|
fn steps(panel : Panel) -> @rabbita.Html {
  let reference = panel.reference
  let checkout = if panel.commit.length() >= 7 &&
    panel.commit.length() <= 40 &&
    panel.commit.iter().all(c => c.is_ascii_hexdigit()) {
    "git checkout --detach \{panel.commit}\n"
  } else {
    ""
  }
  @html.details(id="steps", [
    @html.summary("如何复现这次比较？"),
    @html.ol([
      @html.li([
        @html.text(
          "下载 JSON，保存所选样本、Native 参考、三端输出或失败原因及误差指标。当前输入为",
        ),
        @html.code(id="input", panel.sample.input().stringify()),
      ]),
      @html.li([
        @html.text(
          "在 Linux 或 WSL 准备 MoonBit RC3、C 编译器、Git、GNU sha256sum、unzip 和 diff。检出当前站点的 Lab 版本 ",
        ),
        @html.code(id="lab-commit", panel.commit),
        @html.text(
          "，在仓库根目录更新索引并生成 Native 参考。",
        ),
        @html.code(
          id="setup",
          "git clone https://github.com/pu-007/gaborsight-lab.git\ncd gaborsight-lab\n\{checkout}",
        ),
        @html.code(id="command", reference.command),
      ]),
      @html.li([
        @html.text("在生成的 native.json 中按样本 ID "),
        @html.code(id="case-id", panel.sample.id),
        @html.text(
          " 找到对应输出。灰度字节按行排列，从左到右、从上到下逐个比较。差异图中黑色表示相同，差 8 灰阶及以上显示为白色。",
        ),
      ]),
    ]),
    @html.p(
      id="source",
      "Mooncakes · pu-007/gaborsight-science@\{reference.scienceVersion} · ZIP SHA-256 \{reference.scienceSha256}",
    ),
  ])
}

///|
fn view(model : Model, emit : @cmd.Emit[Msg]) -> @rabbita.Html {
  let content = match model {
    Loading =>
      [
        heading(false, @cmd.none),
        @html.p(
          id="summary",
          attrs=@html.Attrs::build().role("status"),
          "正在加载 Native 参考…",
        ),
      ]
    LoadFailed(path) =>
      [
        heading(false, @cmd.none),
        @html.p(id="failure", attrs=@html.Attrs::build().role("alert"), [
          @html.text(
            match path {
              "version.json" =>
                "version.json 加载失败或与当前页面版本不符。请刷新重试，站点更新期间请稍后再试。"
              "native.json" =>
                "native.json 加载失败或无法验证参考文件与本次构建一致，请刷新重试。"
              _ =>
                "\{path} 加载或校验失败，请检查网络后刷新页面。"
            },
          ),
          @html.a(href="", escape=true, "刷新重试"),
        ]),
        @html.p(
          id="summary",
          attrs=@html.Attrs::build().data_set("status", "error"),
          "参考不可用，无法比较",
        ),
      ]
    Ready(panel) =>
      [
        heading(panel.complete(), emit(Download)),
        board(panel, emit),
        results_table(panel, emit),
        steps(panel),
      ]
  }
  @html.main_(class="wrap", content)
}
