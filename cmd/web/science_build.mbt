///|
/// The original checkpoint format used only a Git revision. Builds that
/// change the dependency record the exact package bytes and resolution kind.
#derive(Eq, ToJson, FromJson)
priv struct SciencePackage {
  version : String
  kind : String
  sha256 : String
}

///|
#derive(Eq)
priv struct ScienceBuild {
  revision : String?
  artifact : SciencePackage?
}

///|
let single_legacy_build : ScienceBuild = {
  revision: Some("1c5ae7764b2d479d2c2916fbb76e544935b936f0"),
  artifact: None,
}

///|
let triplet_legacy_build : ScienceBuild = {
  revision: Some("db05214ff70e81e715b5ec2ae1057fed5aa64835"),
  artifact: None,
}

///|
let training_source_build : ScienceBuild = {
  revision: Some("c1694687b784927f93ce15d4f0751a7bf0060c40"),
  artifact: None,
}

///|
fn installed_science() -> ScienceBuild? {
  Some(single_legacy_build)
}

///|
fn triplet_science() -> ScienceBuild? {
  Some(triplet_legacy_build)
}

///|
fn TrialPlanSource::build(self : TrialPlanSource) -> ScienceBuild {
  { revision: self.science_revision, artifact: self.science_package, }
}
