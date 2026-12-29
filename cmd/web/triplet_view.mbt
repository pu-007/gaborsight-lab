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
      ..[
        Single,
        ClearFull,
        TripletCenterContrast,
        TripletFlankerSpacing,
        TripletUnflankedControl,
        Moving,
        Crowding,
        CrowdingDirection,
      ].map(kind => {
        @html.a(
          href=kind.config_href(SessionA),
          escape=true,
          "实验配置 · " + kind.label(),
        )
      }),
      @html.a(href="?mode=backup", escape=true, "备份与恢复"),
    ],
  )
}

///|
fn triplet_instructions(protocol : TripletProtocol) -> Array[@rabbita.Html] {
  [@html.p(triplet_protocol_copy(protocol).instructions)]
}
