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
fn training_links() -> @rabbita.Html {
  @html.nav(
    class="tools training-entry",
    attrs=@html.Attrs::build().aria_label("训练模式"),
    [
      @html.a(
        href=TrainingMode::SingleTarget.href(SessionA),
        escape=true,
        "进入单图训练",
      ),
      ..[CenterContrast, FlankerSpacing, UnflankedControl].map(protocol => {
        @html.a(href=protocol.href(SessionA), escape=true, protocol.label())
      }),
      ..[CenterContrastFull, FlankerSpacingFull, UnflankedControlFull].map(protocol => {
        @html.a(href=protocol.href(SessionA), escape=true, protocol.label())
      }),
      @html.a(
        href=TrainingMode::ClearImage.href(SessionA),
        escape=true,
        if clear_science() is Some(_) {
          "进入清晰图像演示"
        } else {
          "清晰图像演示（依赖未核验）"
        },
      ),
      @html.a(
        href=TrainingMode::ClearFullImage.href(SessionA),
        escape=true,
        if clear_science() is Some(_) {
          "进入清晰图像实验"
        } else {
          "清晰图像实验（依赖未核验）"
        },
      ),
      @html.a(
        href=TrainingMode::MovingGabor.href(SessionA),
        escape=true,
        "进入移图训练",
      ),
      @html.a(
        href=TrainingMode::Crowding.href(SessionA),
        escape=true,
        "进入拥挤训练",
      ),
      @html.a(
        href=TrainingMode::CrowdingDirection.href(SessionA),
        escape=true,
        "进入拥挤方向识别",
      ),
    ],
  )
}

///|
fn triplet_instructions(protocol : TripletProtocol) -> Array[@rabbita.Html] {
  let condition = match protocol {
    CenterContrast | CenterContrastFull =>
      "两段都有同一对侧翼，中心到单翼为 3σ（0.6°）。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。"
    FlankerSpacing | FlankerSpacingFull =>
      "两段都有同一对侧翼，中心对比度 0.4，侧翼各为 0.2。中心到单翼的距离从 3λ（0.5°）开始，每步 0.5λ，范围 2–6λ。"
    UnflankedControl | UnflankedControlFull =>
      "单独呈现与固定间距协议匹配的中心目标。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。"
  }
  [
    @html.p(condition),
    @html.p(
      "连续答对三次降低调节量，答错一次提高调节量。每次调整后重新计连对。",
    ),
  ]
}
