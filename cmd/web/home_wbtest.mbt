///|
fn home_test_entries() -> Array[HomeEntry] {
  let entries : Array[HomeEntry] = [
    home_entry("进入单图训练", TrainingMode::SingleTarget.href(SessionA)),
    home_entry(
      "进入清晰图像演示",
      TrainingMode::ClearImage.href(SessionA),
    ),
    home_entry(
      "进入清晰图像实验",
      TrainingMode::ClearFullImage.href(SessionA),
    ),
    home_entry("进入移图训练", TrainingMode::MovingGabor.href(SessionA)),
    home_entry("进入拥挤训练", TrainingMode::Crowding.href(SessionA)),
    home_entry(
      "进入拥挤方向识别",
      TrainingMode::CrowdingDirection.href(SessionA),
    ),
    home_entry(
      "实验配置 · 单图检测",
      ExperimentKind::Single.config_href(SessionA),
    ),
    home_entry(
      "实验配置 · 清晰图像实验",
      ExperimentKind::ClearFull.config_href(SessionA),
    ),
    home_entry(
      "实验配置 · 移图训练",
      ExperimentKind::Moving.config_href(SessionA),
    ),
    home_entry(
      "实验配置 · " + ExperimentKind::Crowding.label(),
      ExperimentKind::Crowding.config_href(SessionA),
    ),
    home_entry(
      "实验配置 · 拥挤方向识别",
      ExperimentKind::CrowdingDirection.config_href(SessionA),
    ),
    home_entry("备份与恢复", "?mode=backup"),
  ]
  for group in home_triplet_protocol_groups() {
    for entry in [group.demo, group.full, group.config] {
      entries.push(home_entry(group.title + "：" + entry.label, entry.href))
    }
  }
  entries
}

///|
fn home_has_unique_strings(values : Array[String]) -> Bool {
  let sorted = values.copy()..sort()
  for index in 1..<sorted.length() {
    if sorted[index] == sorted[index - 1] {
      return false
    }
  }
  true
}

///|
test "home catalog preserves every public training and configuration route" {
  let entries = home_test_entries()
  assert_eq(entries.length(), 21)
  assert_true(home_has_unique_strings(entries.map(entry => entry.label)))
  assert_true(home_has_unique_strings(entries.map(entry => entry.href)))
  let hrefs = entries.map(entry => entry.href)
  for
    required in [
      "?mode=single&session=a", "?mode=triplet&protocol=contrast&session=a", "?mode=triplet&protocol=spacing&session=a",
      "?mode=triplet&protocol=control&session=a", "?mode=triplet&protocol=contrast-full&session=a",
      "?mode=triplet&protocol=spacing-full&session=a", "?mode=triplet&protocol=control-full&session=a",
      "?mode=clear&session=a", "?mode=clear-full&session=a", "?mode=moving&session=a",
      "?mode=crowding&session=a", "?mode=crowding-direction&session=a", "?mode=single&session=a&configure=1",
      "?mode=clear-full&session=a&configure=1", "?mode=moving&session=a&configure=1",
      "?mode=crowding&session=a&configure=1", "?mode=crowding-direction&session=a&configure=1",
      "?mode=triplet&protocol=contrast-full&session=a&configure=1", "?mode=triplet&protocol=spacing-full&session=a&configure=1",
      "?mode=triplet&protocol=control-full&session=a&configure=1", "?mode=backup",
    ] {
    assert_true(hrefs.contains(required))
  }
}
