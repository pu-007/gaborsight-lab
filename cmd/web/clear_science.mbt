///|
/// The registry release supplies ContrastPair for the clear-image protocol.
fn clear_science() -> ClearScience? {
  compiled_science.map(build => {
    (
      build,
      (reference, relative_increment) => {
        let pair = @photometry.ContrastPair::new(
          reference~,
          relative_increment~,
        ) catch {
          _ => return None
        }
        Some((pair.low, pair.high))
      },
    )
  })
}
