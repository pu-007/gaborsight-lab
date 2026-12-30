///|
fn clear_pair() -> (Double, Double) -> (Double, Double)? {
  (reference, relative_increment) => {
    let pair = @photometry.ContrastPair::new(reference~, relative_increment~) catch {
      _ => return None
    }
    Some((pair.low, pair.high))
  }
}

///|
/// The registry release supplies ContrastPair for the clear-image protocol.
fn clear_science() -> ClearScience? {
  compiled_science.map(build => (build, clear_pair()))
}

///|
fn clear_science_for(build : ScienceBuild) -> ClearScience {
  (build, clear_pair())
}

///|
fn clear_build_supported(build : ScienceBuild) -> Bool {
  build == training_source_build ||
  build == science_020_build ||
  build == science_030_build ||
  build == science_040_build ||
  build == science_050_build ||
  build == science_060_build
}
