///|
let home_gallery_href : String = "./gallery/"

///|
let home_science_url : String = "https://github.com/pu-007/gaborsight-science"

///|
let home_story_url : String = "https://github.com/pu-007/gaborsight-workspace/blob/main/docs/story/evolution.md"

///|
priv struct HomeEntry {
  label : String
  href : String
}

///|
fn home_entry(label : String, href : String) -> HomeEntry {
  { label, href, }
}

///|
priv struct HomeTripletGroup {
  title : String
  note : String
  demo : HomeEntry
  full : HomeEntry
  config : HomeEntry
}

///|
fn home_triplet_protocol_groups() -> Array[HomeTripletGroup] {
  [
    {
      title: "中心对比度",
      note: "固定间距测中心对比度 · 默认协议",
      demo: home_entry("演示 4 题", CenterContrast.href(SessionA)),
      full: home_entry("完整实验", CenterContrastFull.href(SessionA)),
      config: home_entry(
        "配置",
        ExperimentKind::TripletCenterContrast.config_href(SessionA),
      ),
    },
    {
      title: "侧翼间距（探索性）",
      note: "固定对比度调间距 · 探索性估计",
      demo: home_entry("演示 4 题", FlankerSpacing.href(SessionA)),
      full: home_entry("完整实验", FlankerSpacingFull.href(SessionA)),
      config: home_entry(
        "配置",
        ExperimentKind::TripletFlankerSpacing.config_href(SessionA),
      ),
    },
    {
      title: "无侧翼对照",
      note: "单图 · 三图匹配对照",
      demo: home_entry("演示 4 题", UnflankedControl.href(SessionA)),
      full: home_entry("完整实验", UnflankedControlFull.href(SessionA)),
      config: home_entry(
        "配置",
        ExperimentKind::TripletUnflankedControl.config_href(SessionA),
      ),
    },
  ]
}
