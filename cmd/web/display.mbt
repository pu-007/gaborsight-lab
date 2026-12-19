///|
/// A native change can precede delivery of the promise. Only the pending
/// request subscribes to entry, even when the promise never settles.
extern "js" fn watch_entry(entered : () -> Unit) -> () -> Unit =
  #| entered => {
  #|   const check = () => {
  #|     if (document.fullscreenElement === document.documentElement) entered()
  #|   }
  #|   document.addEventListener('fullscreenchange', check)
  #|   return () => document.removeEventListener('fullscreenchange', check)
  #| }

///|
priv suberror EntryWatch {
  Entering(Int32, @cmd.Emit[CalibrationMsg])
}

///|
/// fullscreenchange has no request id. When requests overlap, only the new
/// promise can authorize entry. Keep that decision for its whole lifetime.
fn calibration_subscriptions() -> (Calibration, @cmd.Emit[CalibrationMsg]) -> @sub.Sub {
  let mut outstanding = 0
  let loader = @sub.SubLoader((payload, scheduler) => {
    guard payload is EntryWatch::Entering(id, emit) else { return None }
    let stop = if outstanding == 0 {
      watch_entry(() => scheduler.add(emit(Finished(id, None))))
    } else {
      () => ()
    }
    outstanding += 1
    set_fullscreen(true, (supported, ok) => {
      outstanding -= 1
      let failure = if !supported {
        Some(
          "浏览器不支持全屏。请用支持全屏的桌面浏览器打开此页后重试。",
        )
      } else if !ok {
        Some(
          "无法进入全屏。请允许此页使用全屏，或在独立窗口打开后重试。",
        )
      } else {
        None
      }
      scheduler.add(emit(Finished(id, failure)))
    })
    Some({ unload: _ => stop(), update_tagger: _ => (), })
  })
  (state, emit) => {
    guard state.pending || state.active else { return @sub.none }
    let escape = @sub.on_key_down(
      @cmd.Emit(event => {
        if event.key() == "Escape" && !event.is_composing() && !event.repeat() {
          emit(Request(false))
        } else {
          @cmd.none
        }
      }),
    )
    if state.active {
      return escape
    }
    let entry = @sub.custom_sub(
      "entry-\{state.request}",
      Local,
      Entering(state.request, emit),
      loader,
    )
    @sub.batch([escape, entry])
  }
}

///|
extern "js" fn set_fullscreen(enter : Bool, done : (Bool, Bool) -> Unit) =
  #| (enter, done) => {
  #|   const root = document.documentElement
  #|   if (!root.requestFullscreen || !document.exitFullscreen) return done(false, false)
  #|   try {
  #|     const request = enter ? root.requestFullscreen() : document.exitFullscreen()
  #|     request.then(() => done(true, (document.fullscreenElement === root) === enter),
  #|                  () => done(true, false))
  #|   } catch { done(true, false) }
  #| }

///|
extern "js" fn focus_control(id : String) =
  #| id => document.getElementById(id)?.focus()

///|
extern "js" fn root_is_fullscreen() -> Bool =
  #| () => document.fullscreenElement === document.documentElement

///|
/// The browser cannot abort requestFullscreen. If it enters after cancellation,
/// undo the change only while the model is still idle, never during a retry.
fn release_fullscreen(
  request : Int32,
  emit : @cmd.Emit[CalibrationMsg],
) -> @cmd.Cmd {
  @cmd.custom_cmd(scheduler => {
    if root_is_fullscreen() {
      set_fullscreen(false, (_, ok) => {
        if !ok && root_is_fullscreen() {
          scheduler.add(emit(CleanupFailed(request)))
        }
      })
    }
  })
}

///|
/// The canvas has no border or padding. Allocate only on a CSS size or DPR
/// change, then read back the actual backing store even if it differs.
extern "js" fn read_surface(
  blurred : Bool,
  left : () -> Unit,
  report : (Double, Double, Int32, Int32, Int32, Bool, String, Double) -> Unit,
) =
  #| (blurred, left, report) => {
  #|   const canvas = document.getElementById('surface')
  #|   if (!canvas || document.fullscreenElement !== document.documentElement) return left()
  #|   const {width, height} = canvas.getBoundingClientRect()
  #|   const dpr = window.devicePixelRatio || 1
  #|   const size = [width, height, dpr].join('/')
  #|   if (canvas.dataset.size !== size) {
  #|     canvas.dataset.size = size
  #|     canvas.width = Math.round(width * dpr)
  #|     canvas.height = Math.round(height * dpr)
  #|   }
  #|   const ctx = canvas.getContext('2d')
  #|   const usable = ctx && !ctx.isContextLost?.()
  #|   const bounds = document.getElementById('ruler').getBoundingClientRect()
  #|   const card = document.getElementById('card').getBoundingClientRect()
  #|   const conditions = [screen.width, screen.height, screen.availWidth, screen.availHeight,
  #|     screen.availLeft, screen.availTop, screen.orientation?.angle, screen.colorDepth,
  #|     window.screenX, window.screenY, innerWidth, innerHeight, dpr, window.visualViewport?.scale]
  #|   report(width, height, usable ? canvas.width : 0, usable ? canvas.height : 0,
  #|     Math.floor(bounds.width), !blurred && !document.hidden && document.hasFocus() &&
  #|     document.activeElement?.tagName !== 'IFRAME',
  #|     conditions.join('/'), card.width)
  #| }

///|
/// Watch only during this fullscreen session. Browsers need not fire resize
/// on a move between monitors. Resample on focus and before confirmation too.
extern "js" fn watch_display(sample : (Bool, Bool) -> Unit) =
  #| sample => {
  #|   const canvas = document.getElementById('surface')
  #|   // A cancelled entry and its retry may share one render flush.
  #|   if (!canvas || canvas.dataset.watching) return
  #|   canvas.dataset.watching = 'true'
  #|   const controller = new AbortController()
  #|   const options = {signal: controller.signal}
  #|   const refresh = () => {
  #|     if (document.fullscreenElement !== document.documentElement || !canvas.isConnected) {
  #|       controller.abort()
  #|       clearInterval(timer)
  #|       observer?.disconnect()
  #|       mutations.disconnect()
  #|     }
  #|     if (canvas.isConnected) sample(false, false)
  #|   }
  #|   const timer = setInterval(refresh, 500)
  #|   const observer = window.ResizeObserver && new ResizeObserver(refresh)
  #|   observer?.observe(canvas)
  #|   observer?.observe(document.getElementById('ruler'))
  #|   const mutations = new MutationObserver(records => {
  #|     // A batch can contain width -> 0 -> width before the next sample.
  #|     if (canvas.isConnected && records.some(r => r.oldValue !== canvas.getAttribute(r.attributeName))) {
  #|       sample(false, true)
  #|     }
  #|   })
  #|   const watchDpr = () => {
  #|     window.matchMedia?.(`(resolution: ${window.devicePixelRatio}dppx)`).addEventListener?.('change', () => {
  #|       refresh()
  #|       if (!controller.signal.aborted) watchDpr()
  #|     }, {...options, once: true})
  #|   }
  #|   watchDpr()
  #|   const blur = () => { if (canvas.isConnected) sample(true, false) }
  #|   window.addEventListener('blur', blur, options)
  #|   window.addEventListener('pagehide', blur, options)
  #|   for (const event of ['focus', 'resize', 'pageshow']) window.addEventListener(event, refresh, options)
  #|   for (const event of ['visibilitychange', 'fullscreenchange']) document.addEventListener(event, refresh, options)
  #|   window.visualViewport?.addEventListener('resize', refresh, options)
  #|   screen.orientation?.addEventListener('change', refresh, options)
  #|   canvas.addEventListener('contextlost', refresh, options)
  #|   canvas.addEventListener('contextrestored', refresh, options)
  #|   refresh()
  #|   if (!controller.signal.aborted) mutations.observe(canvas, {
  #|     attributeFilter: ['width', 'height'], attributeOldValue: true
  #|   })
  #| }

///|
fn exit_fullscreen(
  request : Int32,
  emit : @cmd.Emit[CalibrationMsg],
) -> @cmd.Cmd {
  @cmd.custom_cmd(scheduler => {
    set_fullscreen(false, (_, ok) => {
      let failure = if !ok {
        Some("退出失败，请按 Esc 离开全屏。")
      } else {
        None
      }
      scheduler.add(emit(Finished(request, failure)))
    })
  })
}

///|
fn sample_display(
  scheduler : &@cmd.Scheduler,
  emit : @cmd.Emit[CalibrationMsg],
  blurred~ : Bool = false,
  changed~ : Bool = false,
  confirm~ : Bool = false,
) -> Unit {
  read_surface(blurred, () => scheduler.add(emit(Left)), (
    width,
    height,
    pixels_x,
    pixels_y,
    available,
    focused,
    conditions,
    measured,
  ) => {
    let d : Display = {
      width,
      height,
      pixels_x,
      pixels_y,
      available,
      focused,
      conditions,
    }
    scheduler.add(
      emit(
        if confirm {
          Confirm(d, measured)
        } else if changed {
          BufferChanged(d)
        } else {
          Observed(d)
        },
      ),
    )
  })
}

///|
fn calibration_update(
  state : Calibration,
  event : CalibrationMsg,
  emit : @cmd.Emit[CalibrationMsg],
) -> (Calibration, @cmd.Cmd) {
  let next = transition(state, event)
  let effect = match event {
    Request(false) if next.request != state.request =>
      exit_fullscreen(next.request, emit)
    Request(false) if !next.active && (state.pending || state.active) =>
      @cmd.batch([
        release_fullscreen(next.request, emit),
        @cmd.custom_cmd(_ => focus_control("enter")),
      ])
    Finished(_, _) if !next.active && !next.pending && !state.active =>
      release_fullscreen(state.request, emit)
    _ if !state.active && next.active =>
      @cmd.custom_cmd(kind=AfterRender, scheduler => {
        watch_display((blurred, changed) => {
          sample_display(scheduler, emit, blurred~, changed~)
        })
        focus_control("card-width")
      })
    _ if state.active && !next.active =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("enter"))
    Observed(d) | BufferChanged(d) | Confirm(d, _) if d.focused &&
      state.confirmed is Some(_) &&
      next.confirmed is None =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("card-width"))
    Restart if next.active =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("card-width"))
    _ => @cmd.none
  }
  (next, effect)
}
