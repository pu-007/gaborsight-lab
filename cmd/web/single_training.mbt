///|
let single_plan_count = 4

///|
fn single_plan(
  id : Int32,
  cursor : @two_interval.State,
  contrast : Double,
  build~ : ScienceBuild,
) -> TrialPlan {
  let plan = cursor.plan()
  let target = if plan.target_interval == @two_interval.First {
    First
  } else {
    Second
  }
  let source : TrialPlanSource = {
    science_revision: build.revision,
    science_package: build.artifact,
    algorithm_version: @two_interval.algorithm_version,
    random_states: Some((plan.state_before.value, plan.state_after.value)),
  }
  { ..synthetic_plan(target~), id, source, contrast, }
}

///|
fn response_direction(streak : Int32, correct : Bool) -> (Int32, Double) {
  let streak : @staircase.Streak = match streak {
    0 => Zero
    1 => One
    2 => Two
    _ => panic()
  }
  let (streak, step) = streak.respond(correct~)
  let next_streak = match streak {
    Zero => 0
    One => 1
    Two => 2
  }
  let direction = match step {
    Hold => 0.0
    Increase => 1.0
    Decrease => -1.0
  }
  (next_streak, direction)
}

///|
fn single_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let (next_streak, direction) = response_direction(before.streak, correct)
  let change = direction * 0.1
  let (_, cursor) = plan.source.random_states.unwrap()
  // This protocol uses tenths. Round before clamping to avoid accumulated float drift.
  let contrast = (@double.round((before.contrast + change) * 10) / 10)
    .max(0.1)
    .min(0.9)
  let after : StaircaseState = {
    ..before,
    cursor,
    streak: next_streak,
    contrast,
  }
  let next = if plan.id < single_plan_count {
    Some(
      single_plan(
        plan.id + 1,
        try! @two_interval.State::new(cursor),
        contrast,
        build=plan.source.build(),
      ),
    )
  } else {
    None
  }
  StaircaseAdvanceResult::fixed(after, change, next)
}

///|
fn single_renderer(frequency_cpd : Double) -> TrialRenderer {
  let mut target = First
  let prepare_frame = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    target = plan.target
    let width = display.pixels_x
    let height = display.pixels_y
    let left = (width - 512) / 2
    let top = (height - 512) / 2
    try {
      let geometry = @geometry.Display::new(
        reference_mm=inputs.card_mm,
        reference_px=inputs.card_pixels,
        distance_mm=inputs.distance_mm,
      )
      let background = @photometry.LinearLight::new(0.5)
      let window : @frame.Window = {
        left_px: left,
        top_px: top,
        width_px: 512,
        height_px: 512,
      }
      let draw = (contrast : Double) => {
        @frame.generate_local_stimulus(
          display=geometry,
          canvas_width_px=width,
          canvas_height_px=height,
          window~,
          target={
            frequency_cpd,
            sigma_u_deg: 0.25,
            sigma_v_deg: 0.5,
            direction_deg: 0,
            phase_deg: 0,
            contrast,
          },
          background~,
          mode=Nearest,
        )
      }
      let (absent, frame) = match plan.clear_stimulus {
        Some(stimulus) => {
          let (high, low) = if target == First {
            (stimulus.first_contrast, stimulus.second_contrast)
          } else {
            (stimulus.second_contrast, stimulus.first_contrast)
          }
          (draw(low).pixels.gray8, draw(high))
        }
        None => (b"", draw(plan.contrast))
      }
      let background = @quantization.gray8(frame.background_srgb, mode=Nearest)
      single_prepare_pixels(
        absent,
        frame.pixels.gray8,
        background.to_int(),
        width,
        height,
        left,
        top,
        512,
        512,
      )
    } catch {
      _ => false
    }
  }
  let paint = (interval : Interval?) => {
    let label = match interval {
      Some(First) => "first"
      Some(Second) => "second"
      None => "gap"
    }
    single_paint_pixels(interval == Some(target), label)
  }
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    guard display.pixels_x >= 512 && display.pixels_y >= 512 else {
      return Err(
        if plan.clear_stimulus is Some(_) {
          "绘图缓冲宽高均需至少 512 像素，请放大视口后重新校准。"
        } else {
          "Science 渲染器不可用，未开始。"
        },
      )
    }
    if prepare_frame(inputs, display, plan) {
      Ok(None)
    } else {
      Err("Science 渲染器不可用，未开始。")
    }
  }
  (prepare, paint, single_clear_pixels, _ => ())
}

///|
extern "js" fn single_prepare_pixels(
  absent : Bytes,
  gray : Bytes,
  background : Int32,
  width : Int32,
  height : Int32,
  left : Int32,
  top : Int32,
  image_width : Int32,
  image_height : Int32,
) -> Bool =
  #| (absent, gray, background, width, height, left, top, imageWidth, imageHeight) => {
  #|   const canvas = document.getElementById('surface');
  #|   const ctx = canvas?.getContext('2d');
  #|   if (!ctx || ctx.isContextLost?.() || canvas.width !== width || canvas.height !== height) return false;
  #|   const area = imageWidth * imageHeight;
  #|   if (imageWidth <= 0 || imageHeight <= 0 || left < 0 || top < 0 ||
  #|       left + imageWidth > width || top + imageHeight > height ||
  #|       gray.length !== area || (absent.length !== 0 && absent.length !== area)) return false;
  #|   const toImage = bytes => {
  #|     const image = ctx.createImageData(imageWidth, imageHeight);
  #|     for (let i = 0; i < bytes.length; i++) {
  #|       const p = i * 4;
  #|       image.data[p] = image.data[p + 1] = image.data[p + 2] = bytes[i];
  #|       image.data[p + 3] = 255;
  #|     }
  #|     return image;
  #|   };
  #|   try {
  #|     const image = toImage(gray);
  #|     const absentImage = absent.length ? toImage(absent) : null;
  #|     canvas.singleFrame = { image, absentImage, width, height, left, top, background };
  #|   } catch (_) { return false; }
  #|   return true;
  #| }

///|
extern "js" fn single_paint_pixels(signal : Bool, phase : String) -> Bool =
  #| (signal, phase) => {
  #|   const canvas = document.getElementById('surface');
  #|   const frame = canvas?.singleFrame;
  #|   const ctx = canvas?.getContext('2d');
  #|   if (!frame || !ctx || ctx.isContextLost?.() || canvas.width !== frame.width || canvas.height !== frame.height) return false;
  #|   ctx.fillStyle = 'rgb(' + Array(3).fill(frame.background).join(' ') + ')';
  #|   ctx.fillRect(0, 0, canvas.width, canvas.height);
  #|   const image = signal ? frame.image : phase === 'gap' ? null : frame.absentImage;
  #|   if (image) ctx.putImageData(image, frame.left, frame.top);
  #|   canvas.style.zIndex = '5';
  #|   canvas.dataset.trialPhase = phase;
  #|   return true;
  #| }

///|
extern "js" fn single_clear_pixels() =
  #| () => {
  #|   const canvas = document.getElementById('surface');
  #|   if (!canvas) return;
  #|   canvas.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height);
  #|   canvas.style.removeProperty('z-index');
  #|   delete canvas.dataset.trialPhase;
  #|   delete canvas.singleFrame;
  #| }

///|
fn single_storage(slot : SessionSlot, build : ScienceBuild) -> TrialStorage {
  let frequency_cpd = if slot == SessionB { 4.0 } else { 2.0 }
  {
    slot,
    build,
    algorithm: @two_interval.algorithm_version,
    frequency_cpd: Some(frequency_cpd),
    mode: SingleTarget,
  }
}

///|
fn single_initial(slot : SessionSlot) -> StaircaseState {
  {
    cursor: if slot == SessionB {
      30000L
    } else {
      1L
    },
    streak: 0,
    contrast: 0.4,
    spacing_lambda: None,
    session: None,
  }
}

///|
fn single_training(slot : SessionSlot, build : ScienceBuild) -> Training {
  let storage = single_storage(slot, build)
  let frequency_cpd = storage.frequency_cpd.unwrap()
  let session_build = uses_science_session(build)
  let initial = if session_build {
    single_session_initial(slot)
  } else {
    single_initial(slot)
  }
  let seed = initial.cursor
  let start = try! @two_interval.State::new(seed)
  let practice_seed = try! @two_interval.State::new(23L)
  let practice = single_plan(1, practice_seed, 0.6, build~)
  let fresh = trial_state(
    single_plan(1, start, initial.contrast, build~),
    staircase=initial,
    frequency_cpd~,
  )
  {
    storage,
    fresh,
    practice,
    renderer: single_renderer(frequency_cpd),
    advance: if session_build {
      single_session_advance
    } else {
      single_advance
    },
  }
}
