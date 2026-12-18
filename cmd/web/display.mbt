///|
/// Called only from the button command. Never substitute a CSS fullscreen mode.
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
extern "js" fn watch_display(sample : (Bool) -> Unit) =
  #| sample => {
  #|   const canvas = document.getElementById('surface')
  #|   const controller = new AbortController()
  #|   const options = {signal: controller.signal}
  #|   const refresh = () => {
  #|     if (document.fullscreenElement !== document.documentElement || !canvas.isConnected) {
  #|       controller.abort()
  #|       clearInterval(timer)
  #|       observer?.disconnect()
  #|       mutations.disconnect()
  #|     }
  #|     if (canvas.isConnected) sample(false)
  #|   }
  #|   const timer = setInterval(refresh, 500)
  #|   const observer = window.ResizeObserver && new ResizeObserver(refresh)
  #|   observer?.observe(canvas)
  #|   observer?.observe(document.getElementById('ruler'))
  #|   const mutations = new MutationObserver(refresh)
  #|   mutations.observe(canvas, {attributeFilter: ['width', 'height']})
  #|   const watchDpr = () => {
  #|     window.matchMedia?.(`(resolution: ${window.devicePixelRatio}dppx)`).addEventListener?.('change', () => {
  #|       refresh()
  #|       if (!controller.signal.aborted) watchDpr()
  #|     }, {...options, once: true})
  #|   }
  #|   watchDpr()
  #|   window.addEventListener('blur', () => sample(true), options)
  #|   window.addEventListener('pagehide', () => sample(true), options)
  #|   for (const event of ['focus', 'resize', 'pageshow']) window.addEventListener(event, refresh, options)
  #|   for (const event of ['visibilitychange', 'fullscreenchange']) document.addEventListener(event, refresh, options)
  #|   window.visualViewport?.addEventListener('resize', refresh, options)
  #|   screen.orientation?.addEventListener('change', refresh, options)
  #|   canvas.addEventListener('contextlost', refresh, options)
  #|   canvas.addEventListener('contextrestored', refresh, options)
  #|   refresh()
  #| }

///|
fn fullscreen(enter : Bool, emit : @cmd.Emit[CalibrationMsg]) -> @cmd.Cmd {
  @cmd.custom_cmd(scheduler => {
    set_fullscreen(enter, (supported, ok) => {
      let event : CalibrationMsg = if !supported {
        Failed(
          "浏览器不支持全屏。请用支持全屏的桌面浏览器打开此页后重试。",
        )
      } else if !ok && enter {
        Failed(
          "无法进入全屏。请允许此页使用全屏，或在独立窗口打开后重试。",
        )
      } else if !ok {
        Failed("退出失败，请按 Esc 离开全屏。")
      } else if enter {
        Entered
      } else {
        Left
      }
      scheduler.add(emit(event))
    })
  })
}

///|
fn sample_display(
  scheduler : &@cmd.Scheduler,
  emit : @cmd.Emit[CalibrationMsg],
  blurred~ : Bool = false,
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
      emit(if confirm { Confirm(d, measured) } else { Observed(d) }),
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
    Entered =>
      @cmd.custom_cmd(kind=AfterRender, scheduler => {
        watch_display(blurred => sample_display(scheduler, emit, blurred~))
        focus_control("card-width")
      })
    Left => @cmd.custom_cmd(kind=AfterRender, _ => focus_control("enter"))
    Observed(d) | Confirm(d, _) if d.focused &&
      state.confirmed is Some(_) &&
      next.confirmed is None =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("card-width"))
    Restart =>
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("card-width"))
    _ => @cmd.none
  }
  (next, effect)
}
