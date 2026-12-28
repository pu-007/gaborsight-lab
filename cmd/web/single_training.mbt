///|
let science_revision = "1c5ae7764b2d479d2c2916fbb76e544935b936f0"

///|
let single_plan_count = 4

///|
fn single_plan(
  id : Int32,
  cursor : @two_interval.State,
  contrast : Double,
) -> TrialPlan {
  let plan = cursor.plan()
  let target = if plan.target_interval == @two_interval.First {
    First
  } else {
    Second
  }
  let source : TrialPlanSource = {
    science_revision: Some(science_revision),
    algorithm_version: @two_interval.algorithm_version,
    random_states: Some((plan.state_before.value, plan.state_after.value)),
  }
  { ..synthetic_plan(target~), id, source, contrast, }
}

///|
fn single_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> (StaircaseState, Double, TrialPlan?) {
  let streak : @staircase.Streak = match before.streak {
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
  let change = match step {
    Hold => 0.0
    Increase => 0.1
    Decrease => -0.1
  }
  let (_, cursor) = plan.source.random_states.unwrap()
  // This protocol uses tenths. Round before clamping to avoid accumulated float drift.
  let contrast = (@double.round((before.contrast + change) * 10) / 10)
    .max(0.1)
    .min(0.9)
  let after : StaircaseState = { cursor, streak: next_streak, contrast, }
  let next = if plan.id < single_plan_count {
    Some(
      single_plan(plan.id + 1, try! @two_interval.State::new(cursor), contrast),
    )
  } else {
    None
  }
  (after, change, next)
}

///|
fn single_renderer(frequency_cpd : Double) -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    target = plan.target
    let width = display.pixels_x
    let height = display.pixels_y
    guard width >= 512 && height >= 512 else { return false }
    try {
      let geometry = @geometry.Display::new(
        reference_mm=inputs.card_mm,
        reference_px=inputs.card_pixels,
        distance_mm=inputs.distance_mm,
      )
      let left = (width - 512) / 2
      let top = (height - 512) / 2
      let frame = @frame.generate_local_stimulus(
        display=geometry,
        canvas_width_px=width,
        canvas_height_px=height,
        window={ left_px: left, top_px: top, width_px: 512, height_px: 512, },
        target={
          frequency_cpd,
          sigma_u_deg: 0.25,
          sigma_v_deg: 0.5,
          direction_deg: 0,
          phase_deg: 0,
          contrast: plan.contrast,
        },
        background=@photometry.LinearLight::new(0.5),
        mode=Nearest,
      )
      let background = @quantization.gray8(frame.background_srgb, mode=Nearest)
      single_prepare_pixels(
        frame.pixels.gray8,
        background.to_int(),
        width,
        height,
        left,
        top,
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
  (prepare, paint, single_clear_pixels, _ => ())
}

///|
extern "js" fn single_prepare_pixels(
  gray : Bytes,
  background : Int32,
  width : Int32,
  height : Int32,
  left : Int32,
  top : Int32,
) -> Bool =
  #| (gray, background, width, height, left, top) => {
  #|   const canvas = document.getElementById('surface');
  #|   const ctx = canvas?.getContext('2d');
  #|   if (!ctx || ctx.isContextLost?.() || canvas.width !== width || canvas.height !== height) return false;
  #|   const image = ctx.createImageData(512, 512);
  #|   for (let i = 0; i < gray.length; i++) {
  #|     const p = i * 4;
  #|     image.data[p] = image.data[p + 1] = image.data[p + 2] = gray[i];
  #|     image.data[p + 3] = 255;
  #|   }
  #|   canvas.singleFrame = { image, width, height, left, top, background };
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
  #|   if (signal) ctx.putImageData(frame.image, frame.left, frame.top);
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
fn single_training(slot_name : String) -> Training {
  let (slot, frequency_cpd, seed) = if slot_name == "b" {
    (SessionB, 4.0, 30000L)
  } else {
    (SessionA, 2.0, 1L)
  }
  let start = try! @two_interval.State::new(seed)
  let practice_seed = try! @two_interval.State::new(23L)
  let practice = single_plan(1, practice_seed, 0.6)
  let fresh = trial_state(
    single_plan(1, start, 0.4),
    staircase={ cursor: start.value, streak: 0, contrast: 0.4, },
    frequency_cpd~,
  )
  {
    storage: {
      slot,
      revision: science_revision,
      algorithm: @two_interval.algorithm_version,
      frequency_cpd: Some(frequency_cpd),
    },
    fresh,
    practice,
    renderer: single_renderer(frequency_cpd),
    advance: single_advance,
  }
}
