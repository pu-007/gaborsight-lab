///|
test "swapping intervals retains flankers in both masked intervals" {
  let start : Preview = { protocol: Detection, target_first: true, }
  assert_eq(start.label(first=false), "空白背景")
  let swapped = update(update(start, Select(Masking)), Swap)
  assert_eq(swapped.label(first=true), "仅有侧翼")
  assert_eq(swapped.label(first=false), "侧翼 + 中心目标")
  assert_eq(
    update(swapped, Select(Detection)).label(first=false),
    "中心目标",
  )
}
