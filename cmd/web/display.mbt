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
  #| id => {
  #|   const target = document.getElementById(id);
  #|   if (!target) return;
  #|   target.focus();
  #|   target.scrollIntoView({block: 'nearest', inline: 'nearest'});
  #| }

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
        if ok {
          scheduler.add(emit(CleanupExited(request)))
        } else if root_is_fullscreen() {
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
extern "js" fn stop_display() =
  #| () => document.getElementById('surface')?.stopWatching?.()

///|
/// Watch only during this fullscreen session. Browsers need not fire resize
/// on a move between monitors. Resample on focus and before confirmation too.
extern "js" fn watch_display(sample : (Bool, Bool) -> Unit) =
  #| sample => {
  #|   const canvas = document.getElementById('surface')
  #|   // Two sessions can share a canvas when exit and retry fit in one frame.
  #|   if (!canvas) return
  #|   canvas.stopWatching?.()
  #|   const controller = new AbortController()
  #|   const options = {signal: controller.signal}
  #|   const refresh = () => {
  #|     if (controller.signal.aborted) return
  #|     if (document.fullscreenElement !== document.documentElement || !canvas.isConnected) {
  #|       canvas.stopWatching()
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
  #|   canvas.stopWatching = () => {
  #|     controller.abort()
  #|     clearInterval(timer)
  #|     observer?.disconnect()
  #|     mutations.disconnect()
  #|     delete canvas.stopWatching
  #|   }
  #|   const watchDpr = () => {
  #|     window.matchMedia?.(`(resolution: ${window.devicePixelRatio}dppx)`).addEventListener?.('change', () => {
  #|       refresh()
  #|       if (!controller.signal.aborted) watchDpr()
  #|     }, {...options, once: true})
  #|   }
  #|   watchDpr()
  #|   const blur = () => { if (canvas.isConnected) sample(true, false) }
  #|   const pagehide = () => {
  #|     // Unload cannot await Web Locks; let the interruption write synchronously.
  #|     window.__gaborSightUnloading = true
  #|     if (canvas.isConnected) sample(true, false)
  #|   }
  #|   window.addEventListener('blur', blur, options)
  #|   window.addEventListener('pagehide', pagehide, options)
  #|   for (const event of ['focus', 'resize', 'pageshow']) window.addEventListener(event, refresh, options)
  #|   window.addEventListener('pageshow', () => {
  #|     window.__gaborSightUnloading = false
  #|   }, options)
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
/// fullscreenchange has no request id. Even an already resolved request may
/// have events queued, so only the promise for this request can grant entry.
fn fullscreen(
  enter : Bool,
  request : Int32,
  emit : @cmd.Emit[CalibrationMsg],
) -> @cmd.Cmd {
  @cmd.custom_cmd(scheduler => {
    set_fullscreen(enter, (supported, ok) => {
      let failure = if !supported {
        Some(
          "浏览器不支持全屏。请用支持全屏的桌面浏览器打开此页后重试。",
        )
      } else if !ok && enter {
        Some(
          "无法进入全屏。请允许此页使用全屏，或在独立窗口打开后重试。",
        )
      } else if !ok {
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
    _ if next.request != state.request =>
      fullscreen(!next.active, next.request, emit)
    Cancel | Request(false) if !next.active && (state.pending || state.active) =>
      @cmd.batch([
        release_fullscreen(next.request, emit),
        @cmd.custom_cmd(kind=AfterRender, _ => focus_control("enter")),
      ])
    Finished(id, Some(_)) if state.pending &&
      !state.active &&
      state.request == id =>
      @cmd.batch([
        release_fullscreen(id, emit),
        @cmd.custom_cmd(kind=AfterRender, _ => focus_control("enter")),
      ])
    Finished(_, None) if !state.active && !state.pending =>
      release_fullscreen(state.request, emit)
    _ if !state.active && next.active =>
      @cmd.custom_cmd(kind=AfterRender, scheduler => {
        // Removing the preview can leave focus on body until the first sample
        // sets the slider's range. Let the heading carry an immediate retry.
        focus_calibration_heading()
        watch_display((blurred, changed) => {
          sample_display(scheduler, emit, blurred~, changed~)
        })
      })
    Observed(_) | BufferChanged(_) if state.display is None &&
      next.display is Some(_) =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_calibration_slider())
    _ if state.active && !next.active =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("enter"))
    Observed(d) | BufferChanged(d) | Confirm(d, _) if d.focused &&
      state.confirmed is Some(_) &&
      next.confirmed is None =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_calibration_slider())
    Restart if next.active =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_calibration_slider())
    Adjust(_) if state.active && next.active =>
      @cmd.custom_cmd(kind=AfterRender, _ => keep_calibration_slider_in_view())
    _ => @cmd.none
  }
  if state.active && !next.active {
    (next, @cmd.batch([@cmd.custom_cmd(_ => stop_display()), effect]))
  } else {
    (next, effect)
  }
}

///|
extern "js" fn focus_calibration_heading() =
  #| () => {
  #|   if (document.activeElement === document.body) {
  #|     document.getElementById('calibration-heading')?.focus({preventScroll: true})
  #|   }
  #| }
