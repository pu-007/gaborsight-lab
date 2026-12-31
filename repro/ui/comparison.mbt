///|
fn Panel::complete(self : Panel) -> Bool {
  backends.all(key => {
    self.results.get(key) is Some(outcome) && outcome != Pending
  })
}

///|
fn Panel::choose(self : Panel, key : Parameter, value : String) -> Sample {
  let mut candidates = self.reference.cases.filter(sample => {
    key.value(sample.params).to_string() == value
  })
  for other in parameters {
    let matches = candidates.filter(sample => {
      other.value(sample.params) == other.value(self.sample.params)
    })
    if !matches.is_empty() {
      candidates = matches
    }
  }
  candidates.get(0).unwrap_or(self.sample)
}

///|
fn measure(
  expected : Array[Int32],
  actual : Bytes,
  elapsed : Double,
) -> Outcome {
  guard expected.length() == actual.length() && !actual.is_empty() else {
    return Failed("灰度字节类型或长度不符")
  }
  guard elapsed.is_finite() && elapsed >= 0 else {
    return Failed("运行耗时无效")
  }
  let mut different = 0
  let mut max_error = 0
  let mut squares = 0.0
  for i, value in expected {
    let diff = (actual[i].to_int() - value).abs()
    if diff != 0 {
      different += 1
    }
    max_error = max_error.max(diff)
    squares += (diff * diff).to_double()
  }
  Measured({
    pixels: actual,
    elapsed_ms: elapsed,
    different,
    max_error,
    rmse: (squares / expected.length().to_double()).sqrt(),
  })
}

///|
fn difference_image(expected : Array[Int32], actual : Bytes) -> Bytes {
  Bytes::makei(expected.length(), i => {
    ((actual[i].to_int() - expected[i]).abs() * 32).min(255).to_byte()
  })
}

///|
fn Sample::input(self : Sample) -> Json {
  {
    "id": self.id,
    "width": self.width,
    "height": self.height,
    "params": Json(self.params),
  }
}

///|
fn Panel::report(self : Panel) -> Json? {
  guard self.complete() else { return None }
  let outputs : Map[String, Json] = Map([])
  for key in backends {
    let outcome = self.results[key]
    outputs[key.key()] = match outcome {
      Measured(m) =>
        {
          "status": "ok",
          "pixels": Json(m.pixels.to_array()),
          "elapsedMs": m.elapsed_ms,
          "differentPixels": m.different,
          "maxError": m.max_error,
          "rmse": m.rmse,
        }
      _ => { "status": outcome.status(), "reason": outcome.reason() }
    }
  }
  let reference = self.reference
  Some({
    "schema": reference.schema,
    "scienceVersion": reference.scienceVersion,
    "scienceSha256": reference.scienceSha256,
    "command": reference.command,
    "labCommit": self.commit,
    "pixelFormat": "gray8",
    "pixelOrder": "row-major",
    "selectedBackend": self.selected.key(),
    "input": self.sample.input(),
    "reference": { "backend": "native", "pixels": Json(self.sample.pixels) },
    "results": Json::object(outputs),
  })
}
