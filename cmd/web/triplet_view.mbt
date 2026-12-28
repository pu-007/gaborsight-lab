///|
fn session_href(protocol : TripletProtocol?, slot : SessionSlot) -> String {
  match protocol {
    Some(protocol) => protocol.href(slot)
    None => "?mode=single&session=" + slot.name()
  }
}

///|
fn training_links() -> @rabbita.Html {
  @html.nav(
    class="tools training-entry",
    attrs=@html.Attrs::build().aria_label("训练模式"),
    [
      @html.a(
        href=session_href(None, SessionA),
        escape=true,
        "进入单图训练",
      ),
      ..[CenterContrast, FlankerSpacing, UnflankedControl].map(protocol => {
        @html.a(href=protocol.href(SessionA), escape=true, protocol.label())
      }),
    ],
  )
}

///|
fn triplet_instructions(protocol : TripletProtocol) -> Array[@rabbita.Html] {
  let condition = match protocol {
    CenterContrast =>
      "两段都有同一对侧翼，中心到单翼为 3σ（0.6°）。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。"
    FlankerSpacing =>
      "两段都有同一对侧翼，中心对比度 0.4，侧翼各为 0.2。中心到单翼的距离从 3λ（0.5°）开始，每步 0.5λ，范围 2–6λ。"
    UnflankedControl =>
      "单独呈现与固定间距协议匹配的中心目标。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。"
  }
  [
    @html.p(condition),
    @html.p(
      "连续答对三次降低调节量，答错一次提高调节量。每次调整后重新计连对。",
    ),
  ]
}
