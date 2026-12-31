///|
/// Lab version displayed in the public application. The static site build also
/// records the deployed commit and Science package identity in build-info.js.
let compiled_lab_version : String = "0.6.1"

///|
let lab_repository_url : String = "https://github.com/pu-007/gaborsight-lab"

///|
let lab_docs_url : String = "https://github.com/pu-007/gaborsight-lab/blob/main/README.md"

///|
extern "js" fn build_info_field(key : String) -> String =
  #| key => {
  #|   try {
  #|     const info = globalThis.GABORSIGHT_BUILD_INFO;
  #|     if (!info || typeof info !== 'object') return '';
  #|     const value = info[key];
  #|     return typeof value === 'string' ? value : '';
  #|   } catch (_) {
  #|     return '';
  #|   }
  #| }

///|
fn site_lab_version() -> String {
  let value = build_info_field("labVersion")
  if value.is_empty() {
    compiled_lab_version
  } else {
    value
  }
}

///|
fn compiled_science_package() -> (String, String) {
  match compiled_science {
    Some({ artifact: Some(pkg), .. }) => (pkg.version, pkg.sha256)
    _ => ("未知", "")
  }
}

///|
fn site_science_version() -> String {
  let value = build_info_field("scienceVersion")
  if value.is_empty() {
    compiled_science_package().0
  } else {
    value
  }
}

///|
fn site_science_sha_prefix() -> String {
  let value = build_info_field("scienceSha256")
  let sha = if value.is_empty() { compiled_science_package().1 } else { value }
  if sha.length() >= 8 {
    sha[:8].to_owned()
  } else {
    sha
  }
}

///|
fn site_commit_label() -> String {
  let commit = build_info_field("commit")
  if commit.length() >= 7 {
    commit[:7].to_owned()
  } else if !commit.is_empty() {
    commit
  } else {
    "本地构建"
  }
}

///|
fn first_visit_guide() -> @rabbita.Html {
  @html.section(class="first-visit", [
    @html.h2("第一次使用？"),
    @html.p(
      "这是实验性视觉心理物理应用，不是医学诊断、视力检查或治疗建议，也不声明训练疗效。建议使用桌面电脑、全屏和稳定的显示环境；如感不适请立即停止。",
    ),
    @html.div(class="quick-actions", [
      @html.a(href="?mode=single&session=a", escape=true, "开始单图体验"),
      @html.a(
        href="?mode=single&configure=1&session=a",
        escape=true,
        "选择快速演示或完整流程",
      ),
      @html.a(href="?view=history", escape=true, "查看历史与趋势"),
      @html.a(href="?mode=backup", escape=true, "导入或导出备份"),
      @html.a(href=lab_docs_url, escape=true, "使用说明（GitHub）"),
    ]),
    @html.p(
      "开始前需要全屏校准：屏幕尺寸、缩放和观看距离会改变条纹的视角；换屏、调整缩放或移动座位后请重新校准。",
    ),
    @html.p(
      "训练与校准记录只保存在当前浏览器本地，应用不会主动上传。请用「备份与恢复」保存或迁移记录；静态托管方的访问日志与同源存储边界见页脚说明。",
    ),
    @html.details([
      @html.summary("五种模式与快速演示 / 完整实验的区别"),
      @html.ul([
        @html.li(
          "单图检测：两时段中选择出现 Gabor 的时段；阈值为 Michelson 对比度。",
        ),
        @html.li(
          "三图侧向掩蔽：两时段都有侧翼，选择中心目标出现的时段；含四题演示、完整中心对比度、固定对比度调间距（探索性）与无侧翼对照。",
        ),
        @html.li(
          "清晰图像：选择两个同几何 Gabor 中对比度更高的时段；演示四题，完整实验使用相对增量 Δ。",
        ),
        @html.li(
          "移图：单时段判断中心 Gabor 相对两侧参考的偏移方向（度）。",
        ),
        @html.li(
          "拥挤与方向识别：判断 5×5 Tumbling E 阵列中心是否有 E，或单独判断中心 E 开口方向。",
        ),
      ]),
      @html.p(
        "快速演示 / 四题演示：固定短规则或配置页「快速演示」预设（最多 4 次有效作答），用于熟悉流程，可能没有阈值估计，不用于可靠测量。标准练习为默认短阶梯；完整流程使用更多有效作答和反转（探索性，不提供置信区间或临床结论）。",
      ),
      @html.p(
        "历史与导出：完成或停止会话后退出全屏，可在会话结果 / 历史中心查看阈值、缺失原因和尝试记录，下载 JSON / CSV；本地备份页可导出、预览和只读导入备份。",
      ),
    ]),
  ])
}

///|
fn site_footer() -> @rabbita.Html {
  @html.footer([
    @html.p("本应用不提供医学评估。"),
    @html.p(
      "GaborSight Lab " +
      site_lab_version() +
      " · Science " +
      site_science_version() +
      "（Mooncakes 注册表 " +
      site_science_sha_prefix() +
      "…） · 部署提交 " +
      site_commit_label(),
    ),
    @html.p([
      @html.a(href=lab_repository_url, escape=true, "GitHub 源码"),
      @html.span(" · "),
      @html.a(href=lab_docs_url, escape=true, "使用说明"),
      @html.span(" · "),
      @html.a(
        href="https://github.com/pu-007/gaborsight-lab/blob/main/docs/third-party.md",
        escape=true,
        "第三方许可",
      ),
    ]),
    @html.p(
      "训练与校准记录只保存在当前浏览器本地，应用不会主动上传。静态托管方可能保留服务器访问日志；同一 github.io 账号下的项目共享源，localStorage 不是敏感数据的安全隔离边界，请勿在本应用保存真实身份信息。",
    ),
  ])
}
