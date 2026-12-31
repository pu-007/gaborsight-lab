///|
#derive(Eq, FromJson, ToJson)
priv struct Params {
  frequencyCpd : Double
  orientationDeg : Double
  contrast : Double
  phaseDeg : Double
  ppd : Double
}

///|
#derive(Eq, FromJson)
priv struct Sample {
  id : String
  width : Int32
  height : Int32
  params : Params
  pixels : Array[Int32]
}

///|
#derive(Eq, FromJson)
priv struct Reference {
  schema : Int32
  scienceVersion : String
  scienceSha256 : String
  command : String
  cases : Array[Sample]
}

///|
#derive(Eq, Hash)
priv enum Backend {
  JS
  Wasm
  WasmGC
}

///|
let backends : Array[Backend] = [JS, Wasm, WasmGC]

///|
fn Backend::key(self : Backend) -> String {
  match self {
    JS => "js"
    Wasm => "wasm"
    WasmGC => "wasm-gc"
  }
}

///|
fn Backend::label(self : Backend) -> String {
  match self {
    JS => "JS"
    Wasm => "Wasm"
    WasmGC => "Wasm GC"
  }
}

///|
#derive(Eq)
priv struct Measurement {
  pixels : Bytes
  elapsed_ms : Double
  different : Int32
  max_error : Int32
  rmse : Double
}

///|
#derive(Eq)
priv enum Outcome {
  Pending
  Unavailable
  Failed(String)
  Measured(Measurement)
}

///|
fn Outcome::status(self : Outcome) -> String {
  match self {
    Pending => "loading"
    Unavailable => "unsupported"
    Failed(_) => "error"
    Measured(_) => "ok"
  }
}

///|
fn Outcome::reason(self : Outcome) -> String {
  match self {
    Pending => "计算中"
    Unavailable => "当前浏览器不支持此后端"
    Failed(message) => message
    Measured(_) => ""
  }
}

///|
#derive(Eq)
priv struct Panel {
  reference : Reference
  commit : String
  sample : Sample
  selected : Backend
  generation : Int32
  results : Map[Backend, Outcome]
}

///|
#derive(Eq)
priv enum Model {
  Loading
  LoadFailed(String)
  Ready(Panel)
}

///|
priv enum Parameter {
  Orientation
  Frequency
  Contrast
}

///|
let parameters : Array[Parameter] = [Orientation, Frequency, Contrast]

///|
fn Parameter::value(self : Parameter, p : Params) -> Double {
  match self {
    Orientation => p.orientationDeg
    Frequency => p.frequencyCpd
    Contrast => p.contrast
  }
}

///|
priv enum Msg {
  Loaded(String, String, String, String, Bool)
  StartupError(String)
  Select(Backend)
  Choose(Parameter, String)
  Rerun
  Received(Int32, Backend, Outcome)
  Download
}
