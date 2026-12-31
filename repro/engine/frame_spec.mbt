///|
/// Render a fresh frame for preset 0..11. Return its byte count or zero
/// for an invalid index, invalidating the previous frame on error.
declare pub fn render(index : Int32) -> Int32

///|
/// Row-major sRGB gray8 from the latest frame, or -1 outside its extent.
declare pub fn pixel(index : Int32) -> Int32
