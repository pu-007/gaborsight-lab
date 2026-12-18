///|
/// A teaching diagram only. No stimulus intensities or trial responses.
#derive(Eq, Debug)
enum Protocol {
  Detection
  Masking
}

///|
#derive(Eq)
struct Preview {
  protocol : Protocol
  target_first : Bool
}

///|
enum Msg {
  Select(Protocol)
  Swap
}

///|
fn update(state : Preview, msg : Msg) -> Preview {
  match msg {
    Select(protocol) => { ..state, protocol, }
    Swap => { ..state, target_first: !state.target_first, }
  }
}

///|
fn Preview::label(self : Preview, first~ : Bool) -> String {
  match (self.protocol, self.target_first == first) {
    (Detection, true) => "中心目标"
    (Detection, false) => "空白背景"
    (Masking, true) => "侧翼 + 中心目标"
    (Masking, false) => "仅有侧翼"
  }
}
