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
let science_020_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.2.0",
    kind: "registry",
    sha256: "303d302d0f223dbb4fcb281a8a37b4fec3660b8e5371053ef3f9a33703cde689",
  }),
}

///|
let science_030_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.3.0",
    kind: "registry",
    sha256: "b2720daf8f7039d9089de9b42853895a8cc9546b0e77491ce6d83daa5cf19596",
  }),
}

///|
let science_040_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.4.0",
    kind: "registry",
    sha256: "f4b89570c5fea6a2f45fb04edc95724c27c3df6e3f1f67155501f0470b0404f6",
  }),
}

///|
let science_050_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.5.0",
    kind: "registry",
    sha256: "44739b47b25f5a021ca83d9e1c8a21d313e17820ea76297964e2ee13eadfa869",
  }),
}

///|
let science_060_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.6.0",
    kind: "registry",
    sha256: "3d93a390fec88943ae62afce25046cdbdcfb6a5d40a143d06a079dd14ca64ffc",
  }),
}

///|
let science_061_build : ScienceBuild = {
  revision: None,
  artifact: Some({
    version: "0.6.1",
    kind: "registry",
    sha256: "d6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed",
  }),
}

///|
fn uses_science_session(build : ScienceBuild) -> Bool {
  build == science_030_build ||
  build == science_040_build ||
  supports_adaptive_sessions(build)
}

///|
/// Builds that bundle the adaptive full-mode protocols (moving, crowding,
/// crowding direction, clear full and full triplet sessions). This includes
/// Lab main builds using Science 0.5.0 before the Lab 0.6.0 release.
fn supports_adaptive_sessions(build : ScienceBuild) -> Bool {
  build == science_050_build ||
  build == science_060_build ||
  build == science_061_build
}

///|
fn installed_science() -> ScienceBuild? {
  compiled_science
}

///|
fn triplet_science() -> ScienceBuild? {
  compiled_science
}

///|
fn TrialPlanSource::build(self : TrialPlanSource) -> ScienceBuild {
  { revision: self.science_revision, artifact: self.science_package, }
}
