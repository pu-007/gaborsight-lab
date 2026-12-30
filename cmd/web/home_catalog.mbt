///|
/// The visual gallery is developed in a separate Lab worktree and mounted at
/// `./gallery/`. Keep this single switch false until the integration commit
/// lands; the navigation and project-exploration slots then become live links
/// without another layout change.
let home_gallery_ready : Bool = false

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
fn home_triplet_protocol_rows() -> Array[Array[HomeEntry]] {
  [
    [
      home_entry(CenterContrast.label(), CenterContrast.href(SessionA)),
      home_entry(CenterContrastFull.label(), CenterContrastFull.href(SessionA)),
      home_entry(
        "实验配置 · " + ExperimentKind::TripletCenterContrast.label(),
        ExperimentKind::TripletCenterContrast.config_href(SessionA),
      ),
    ],
    [
      home_entry(FlankerSpacing.label(), FlankerSpacing.href(SessionA)),
      home_entry(FlankerSpacingFull.label(), FlankerSpacingFull.href(SessionA)),
      home_entry(
        "实验配置 · " + ExperimentKind::TripletFlankerSpacing.label(),
        ExperimentKind::TripletFlankerSpacing.config_href(SessionA),
      ),
    ],
    [
      home_entry(UnflankedControl.label(), UnflankedControl.href(SessionA)),
      home_entry(
        UnflankedControlFull.label(),
        UnflankedControlFull.href(SessionA),
      ),
      home_entry(
        "实验配置 · " + ExperimentKind::TripletUnflankedControl.label(),
        ExperimentKind::TripletUnflankedControl.config_href(SessionA),
      ),
    ],
  ]
}
