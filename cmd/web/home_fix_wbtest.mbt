///|
test "home fix triplet groups preserve protocol routes and accessible names" {
  let groups = home_triplet_protocol_groups()
  assert_eq(groups.length(), 3)
  let titles = [
    "中心对比度", "侧翼间距（探索性）", "无侧翼对照",
  ]
  let demo_hrefs = [
    CenterContrast.href(SessionA),
    FlankerSpacing.href(SessionA),
    UnflankedControl.href(SessionA),
  ]
  let full_hrefs = [
    CenterContrastFull.href(SessionA),
    FlankerSpacingFull.href(SessionA),
    UnflankedControlFull.href(SessionA),
  ]
  let config_hrefs = [
    ExperimentKind::TripletCenterContrast.config_href(SessionA),
    ExperimentKind::TripletFlankerSpacing.config_href(SessionA),
    ExperimentKind::TripletUnflankedControl.config_href(SessionA),
  ]
  let all_hrefs : Array[String] = []
  for index in 0..<3 {
    let group = groups[index]
    assert_eq(group.title, titles[index])
    assert_eq(group.demo.label, "演示 4 题")
    assert_eq(group.full.label, "完整实验")
    assert_eq(group.config.label, "配置")
    assert_eq(group.demo.href, demo_hrefs[index])
    assert_eq(group.full.href, full_hrefs[index])
    assert_eq(group.config.href, config_hrefs[index])
    all_hrefs.push(group.demo.href)
    all_hrefs.push(group.full.href)
    all_hrefs.push(group.config.href)
  }
  let sorted = all_hrefs.copy()..sort()
  for index in 1..<sorted.length() {
    assert_true(sorted[index] != sorted[index - 1])
  }
  assert_eq(sorted.length(), 9)
}

///|
test "home fix rendered view keeps new copy and focusable modes heading" {
  let clear = home_mode_clear().render_to_string()
  assert_true(clear.contains("比哪段更清晰"))
  let moving = home_mode_moving().render_to_string()
  assert_true(moving.contains("单时段 · 两键判断"))
  assert_true(moving.contains("1AFC"))
  assert_true(moving.contains("左/下"))
  assert_true(moving.contains("右/上"))
  assert_true(moving.contains("←"))
  assert_true(moving.contains("→"))
  let modes = home_modes().render_to_string()
  assert_true(modes.contains("id=\"modes-title\""))
  assert_true(modes.contains("tabindex=\"-1\""))
  for
    title in [
      "中心对比度", "侧翼间距（探索性）", "无侧翼对照",
    ] {
    assert_true(modes.contains(title))
  }
  for label in ["演示 4 题", "完整实验", "配置"] {
    assert_true(modes.contains(label))
  }
  assert_true(modes.contains("gs-triplet-details"))
}
