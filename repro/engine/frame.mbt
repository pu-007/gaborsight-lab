///|
const SIDE = 96

///|
const PPD = 32.0

///|
const PHASE_DEG = 0.0

///|
priv struct Preset {
  direction_deg : Double
  frequency_cpd : Double
  contrast : Double
}

///|
let presets : Array[Preset] = {
  let result = []
  for direction_deg in [0.0, 45.0, 90.0] {
    for frequency_cpd in [2.0, 4.0] {
      for contrast in [0.4, 0.8] {
        result.push(Preset::{ direction_deg, frequency_cpd, contrast, })
      }
    }
  }
  result
}

///|
/// Synthetic angular grid, sampled at pixel centers. The frequency vector
/// rotates CCW from +x (right) towards +y (up), normal to the stripes.
/// Science applies an additive cosine phase, a circular Gaussian envelope
/// and linear-light modulation before sRGB encoding and nearest gray8.
fn sample_frame(preset : Preset) -> Bytes raise {
  let stimulus = @gabor.Gabor::new(
    frequency_cpd=preset.frequency_cpd,
    direction_deg=preset.direction_deg,
    contrast=preset.contrast,
    phase_deg=PHASE_DEG,
    sigma_u_deg=0.4,
    sigma_v_deg=0.4,
    background=@photometry.LinearLight::new(0.5),
  )
  let center = (SIDE - 1).to_double() / 2.0
  Bytes::makei(SIDE * SIDE, i => {
    let light = stimulus.sample(
      x_deg=((i % SIDE).to_double() - center) / PPD,
      y_deg=(center - (i / SIDE).to_double()) / PPD,
    )
    @quantization.gray8(light.encode(), mode=Nearest)
  })
}

///|
let frame : Ref[Bytes] = Ref(b"")

///|
pub fn render(index : Int32) -> Int32 {
  frame.val = match presets.get(index) {
    Some(preset) => try! sample_frame(preset)
    None => b""
  }
  frame.val.length()
}

///|
pub fn pixel(index : Int32) -> Int32 {
  guard index >= 0 && index < frame.val.length() else { return -1 }
  frame.val[index].to_int()
}

///|
/// Native reference data uses the same preset table and frame reader as
/// the browser exports. Never include these pixels in browser binaries.
pub fn cases() -> Array[Json] {
  presets.mapi((index, preset) => {
    let count = render(index)
    {
      "id": "gabor-\{index}",
      "width": SIDE,
      "height": SIDE,
      "params": {
        "frequencyCpd": preset.frequency_cpd,
        "orientationDeg": preset.direction_deg,
        "contrast": preset.contrast,
        "phaseDeg": PHASE_DEG,
        "ppd": PPD,
      },
      "pixels": Array::makei(count, pixel),
    }
  })
}
