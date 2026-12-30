///|
extern "js" fn pick_backup_file(done : (Bool, String, String) -> Unit) =
  #| done => {
  #|   const input = document.createElement('input');
  #|   input.type = 'file';
  #|   input.accept = '.json,application/json,text/plain';
  #|   input.style.display = 'none';
  #|   document.body.appendChild(input);
  #|   const finish = (ok, name, text) => { input.remove(); done(ok, name, text); };
  #|   input.onchange = () => {
  #|     const file = input.files && input.files[0];
  #|     if (!file) { input.remove(); return; }
  #|     if (file.size > 1000000) {
  #|       finish(false, file.name, '文件大小超过 1000000 字节上限，未读取。');
  #|       return;
  #|     }
  #|     const reader = new FileReader();
  #|     reader.onload = () => finish(true, file.name, String(reader.result || ''));
  #|     reader.onerror = () => finish(false, file.name, '读取本地文件失败，请重试。');
  #|     reader.readAsText(file);
  #|   };
  #|   input.click();
  #| }

///|
#derive(Eq)
priv struct BackupModel {
  preview : BackupPreview?
  file_name : String
  result : BackupCommitResult?
  error : String
  notice : String
  imported : Array[BackupImportedSummary]
}

///|
priv enum BackupMsg {
  BackupChoose
  BackupLoaded(Bool, String, String)
  BackupConfirm
  BackupCancel
  BackupDownload
  BackupExport(String)
  BackupDismiss
}

///|
fn backup_kind_label(kind : String) -> String {
  match kind {
    "history_backup" => "多次历史记录备份"
    "backup_record" => "备份记录"
    "session_export" => "单次训练导出"
    "legacy_export" => "旧版单次训练导出"
    "checkpoint" => "当前运行中的检查点"
    "runtime_state" => "当前页面运行时状态"
    "opaque_raw" => "未验证原始记录"
    "unknown" => "未知结构"
    _ => kind
  }
}

///|
fn backup_threshold_summary(
  threshold : Double?,
  threshold_reason : String,
  threshold_unit : String,
) -> String {
  match threshold {
    Some(value) =>
      if threshold_unit.is_empty() {
        "阈值 \{round_six(value)}"
      } else {
        "阈值 \{round_six(value)}（\{threshold_unit}）"
      }
    None =>
      if threshold_reason.is_empty() {
        "阈值：无"
      } else {
        "阈值缺失：\{threshold_reason}"
      }
  }
}

///|
fn backup_slot_text(slot : String) -> String {
  if slot.is_empty() {
    "未识别"
  } else {
    slot
  }
}

///|
fn backup_stop_text(stop_reason : String) -> String {
  if stop_reason.is_empty() {
    "未停止"
  } else {
    stop_reason
  }
}

///|
fn backup_update(
  model : BackupModel,
  msg : BackupMsg,
  emit : @cmd.Emit[BackupMsg],
) -> (BackupModel, @cmd.Cmd) {
  let store = backup_local_store()
  match msg {
    BackupChoose =>
      (
        model,
        @cmd.custom_cmd(scheduler => {
          pick_backup_file((ok, name, text) => {
            scheduler.add(emit(BackupLoaded(ok, name, text)))
          })
        }),
      )
    BackupLoaded(ok, name, text) =>
      if !ok {
        (
          {
            preview: None,
            file_name: name,
            result: None,
            error: text,
            notice: "",
            imported: backup_imported_records(store),
          },
          @cmd.none,
        )
      } else {
        let preview = backup_preview(text, store)
        let error = if preview.ok {
          ""
        } else {
          "\{preview.error_code}: \{preview.error}"
        }
        (
          {
            preview: Some(preview),
            file_name: name,
            result: None,
            error,
            notice: if preview.ok {
              "只读解析预览完成，尚未修改任何已有存储。请确认导入或取消。"
            } else {
              ""
            },
            imported: backup_imported_records(store),
          },
          @cmd.none,
        )
      }
    BackupConfirm =>
      match model.preview {
        Some(preview) => {
          let result = backup_commit(
            preview,
            store,
            imported_at=backup_now_iso(),
          )
          let error = if result.ok { "" } else { result.error }
          (
            {
              preview: None,
              file_name: model.file_name,
              result: Some(result),
              error,
              notice: if result.ok {
                "导入流程完成。导入记录为只读历史，不能作为当前运行检查点续跑。"
              } else {
                "导入未完成；本次写入已回滚，原有存储保持不变。"
              },
              imported: backup_imported_records(store),
            },
            @cmd.none,
          )
        }
        None => (model, @cmd.none)
      }
    BackupCancel =>
      (
        {
          preview: None,
          file_name: model.file_name,
          result: None,
          error: "",
          notice: "已取消导入，未修改任何已有存储。",
          imported: backup_imported_records(store),
        },
        @cmd.none,
      )
    BackupDownload => {
      let content = backup_build_from_store(store, backup_now_iso())
      (
        {
          ..model,
          notice: "已生成备份文件下载。无法验证的原件会保留在 quarantine 列表中。",
          error: "",
        },
        @cmd.custom_cmd(_ => {
          download_history(
            "gabor-sight-backup.json", "application/json;charset=utf-8", content,
          )
        }),
      )
    }
    BackupExport(key) =>
      match backup_reexport_stored_key(store, key) {
        Some(content) =>
          (
            {
              ..model,
              notice: "已导出该导入记录的当前格式 JSON，可再次导入或独立复算。",
              error: "",
            },
            @cmd.custom_cmd(_ => {
              download_history(
                "gabor-sight-reexport.json", "application/json;charset=utf-8", content,
              )
            }),
          )
        None =>
          (
            {
              ..model,
              error: "无法重新导出该导入记录。",
              notice: "",
            },
            @cmd.none,
          )
      }
    BackupDismiss =>
      (
        {
          preview: None,
          file_name: model.file_name,
          result: None,
          error: "",
          notice: "",
          imported: backup_imported_records(store),
        },
        @cmd.none,
      )
  }
}

///|
fn backup_record_view(record : BackupRecordPreview) -> @rabbita.Html {
  let version = match record.protocol_version {
    Some(value) => " v\{value}"
    None => ""
  }
  let status = match record.state {
    BackupImportable =>
      if record.completed {
        "已完成"
      } else if record.requires_recalibration {
        "未完成；只读保存，续跑必须在当前构建重新校准"
      } else {
        "历史记录"
      }
    BackupExisting => "已存在，不会覆盖"
    BackupDuplicate => "同一备份内重复，已跳过"
    BackupConflict => "与本地同标识记录内容不同，默认不覆盖"
    BackupUnsupported =>
      "不受支持；不导入为有效历史，仅可保留原始记录"
    BackupCorrupt => "校验失败；不会作为有效历史导入"
  }
  let threshold = backup_threshold_summary(
    record.threshold,
    record.threshold_reason,
    record.threshold_unit,
  )
  let summary_line = match record.state {
    BackupImportable | BackupExisting | BackupDuplicate | BackupConflict =>
      "停止 \{backup_stop_text(record.stop_reason)} · \{threshold} · \{status}"
    _ => status
  }
  let mark = match record.state {
    BackupImportable => "↓"
    BackupExisting => "="
    BackupDuplicate => "↻"
    BackupConflict => "!"
    BackupUnsupported => "–"
    BackupCorrupt => "×"
  }
  let lines : Array[@rabbita.Html] = [
    @html.div(class="backup-record-head", [
      @html.span(
        class="backup-state-mark",
        attrs=@html.Attrs::build().aria_hidden("true"),
        mark,
      ),
      @html.strong(
        "记录 \{record.index + 1} · \{record.state.label()} · \{record.protocol}\{version} · 槽 \{backup_slot_text(record.slot)}",
      ),
    ]),
    @html.p(
      "类型 \{backup_kind_label(record.document_kind)} · 模式 \{record.mode} · 有效 \{record.valid_count} / 无效 \{record.invalid_count} / 共 \{record.attempts} 次尝试",
    ),
    @html.p(summary_line),
  ]
  if !record.source.is_empty() {
    lines.push(@html.p("来源 \{record.source}"))
  }
  if !record.detail.is_empty() {
    lines.push(@html.p("说明：\{record.detail}"))
  }
  if !record.code.is_empty() {
    lines.push(@html.p("状态码：\{record.code}"))
  }
  @html.li([
    @html.div(class="backup-record backup-\{record.state.code_name()}", lines),
  ])
}

///|
fn backup_preview_view(
  preview : BackupPreview,
  file_name : String,
  emit : @cmd.Emit[BackupMsg],
) -> Array[@rabbita.Html] {
  let header : Array[@rabbita.Html] = [
    @html.h2("只读导入预览"),
    @html.p(
      id="backup-file",
      "文件 \{file_name} · 类型 \{backup_kind_label(preview.document_kind)} · 格式版本 \{preview.backup_version}",
    ),
    @html.p(
      id="backup-meta",
      "创建时间 \{preview.created_at} · 应用版本 \{preview.app_version}",
    ),
    @html.p(
      id="backup-summary",
      class="backup-summary",
      "共 \{preview.total} 条记录：可导入 \{preview.importable}，已存在 \{preview.existing}，重复 \{preview.duplicate}，冲突 \{preview.conflict}，不支持 \{preview.unsupported}，损坏 \{preview.corrupt}",
    ),
  ]
  if !preview.ok {
    header.push(
      @html.p(
        id="backup-preview-error",
        class="backup-alert",
        "\{preview.error_code}: \{preview.error}",
      ),
    )
  }
  let items : Array[@rabbita.Html] = []
  for record in preview.records {
    items.push(backup_record_view(record))
  }
  header.push(
    @html.div(id="backup-preview", [
      @html.ol(items),
      @html.div(class="tools", [
        @html.button(
          id="backup-confirm",
          class="primary",
          disabled=!preview.can_commit || preview.importable == 0,
          on_click=emit(BackupConfirm),
          "确认导入可验证记录",
        ),
        @html.button(
          id="backup-cancel",
          class="secondary",
          on_click=emit(BackupCancel),
          "取消",
        ),
      ]),
      @html.p(
        "确认后仅写入只读历史记录；已存在、冲突和不支持的记录不会覆盖已有数据。损坏或不支持的原始记录单独保留，不作为训练记录。",
      ),
    ]),
  )
  [@html.section(class="backup-panel backup-preview-panel", header)]
}

///|
fn backup_result_view(
  result : BackupCommitResult,
  emit : @cmd.Emit[BackupMsg],
) -> @rabbita.Html {
  let outcomes : Array[@rabbita.Html] = []
  let mut shown = 0
  for outcome in result.outcomes {
    if shown < 50 {
      outcomes.push(
        @html.li(
          "\{outcome.record_id} · \{outcome.action} · \{outcome.detail}",
        ),
      )
      shown += 1
    }
  }
  @html.section(
    id="backup-result",
    class=if result.ok {
      "backup-panel backup-result ok"
    } else {
      "backup-panel backup-result failed"
    },
    [
      @html.h2("导入结果"),
      @html.p(
        id="backup-result-summary",
        if result.ok {
          "成功：已导入 \{result.imported} 条，已存在 \{result.existing} 条，保留未验证原件 \{result.quarantined} 条，跳过 \{result.skipped} 条，失败 \{result.failed} 条；本次写入 \{result.written_keys.length()} 个键。"
        } else {
          "失败：已导入 \{result.imported} 条，已存在 \{result.existing} 条，保留原件 \{result.quarantined} 条，跳过 \{result.skipped} 条，失败 \{result.failed} 条；写入键 \{result.written_keys.length()} 个。"
        },
      ),
      ..if result.error.is_empty() {
        []
      } else {
        [@html.p(id="backup-result-error", class="backup-alert", result.error)]
      },
      @html.ol(outcomes),
      @html.div(class="tools", [
        @html.button(
          id="backup-dismiss",
          class="secondary",
          on_click=emit(BackupDismiss),
          "继续",
        ),
      ]),
    ],
  )
}

///|
fn backup_imported_view(
  imported : Array[BackupImportedSummary],
  emit : @cmd.Emit[BackupMsg],
) -> Array[@rabbita.Html] {
  let items : Array[@rabbita.Html] = []
  for entry in imported {
    let status = if !entry.valid {
      "校验失败"
    } else if entry.completed {
      "已完成 · 只读历史"
    } else {
      "未完成 · 需重新校准，只读历史"
    }
    let threshold = backup_threshold_summary(
      entry.threshold,
      entry.threshold_reason,
      entry.threshold_unit,
    )
    let children : Array[@rabbita.Html] = [
      @html.strong(
        "已导入 · \{entry.protocol} · 槽 \{backup_slot_text(entry.slot)} · \{entry.mode}",
      ),
      @html.p(
        "标识 \{entry.record_id} · \{status} · 有效 \{entry.valid_count} / 无效 \{entry.invalid_count} / 共 \{entry.attempts} 次尝试",
      ),
      @html.p(
        "停止 \{backup_stop_text(entry.stop_reason)} · \{threshold} · 导入时间 \{entry.imported_at}",
      ),
      @html.p("说明：\{entry.detail}"),
    ]
    if entry.requires_recalibration {
      children.push(
        @html.p("该记录未完成；当前应用不提供无校准续跑。"),
      )
    }
    if entry.valid {
      children.push(
        @html.button(
          id="imported-export-\{entry.record_id}",
          class="backup-export",
          on_click=emit(BackupExport(entry.key)),
          "导出 JSON",
        ),
      )
    }
    items.push(@html.li([@html.div(class="backup-imported", children)]))
  }
  [
    @html.section(
      id="backup-imported",
      class="backup-panel backup-imported-panel",
      [
        @html.h2("已导入历史（只读）"),
        ..if items.is_empty() {
          [
            @html.p(
              id="backup-imported-empty",
              "尚无导入的历史记录。",
            ),
          ]
        } else {
          [@html.ol(items)]
        },
      ],
    ),
  ]
}

///|
fn backup_page_view(
  model : BackupModel,
  emit : @cmd.Emit[BackupMsg],
) -> @rabbita.Html {
  @html.main_(
    id="backup-page",
    class="backup-page",
    [
      @html.header([
        @html.strong("GaborSight Lab"),
        @html.nav(class="tools", [
          @html.a(href="?view=history", escape=true, "历史中心"),
          @html.a(href="./", escape=true, "返回训练首页"),
        ]),
      ]),
      @html.div(class="backup-head", [
        @html.h1("本地备份与恢复"),
        @html.p(
          "所有操作仅在本机浏览器完成，不上传数据。导入前先只读解析和校验，确认前不修改已有存储。",
        ),
      ]),
      @html.div(class="backup-toolbar", [
        @html.section(class="backup-panel backup-export-panel", [
          @html.h2("导出备份"),
          @html.p(
            "生成包含当前检查点与导入历史的 JSON 文件，可离线保存或迁移到其他浏览器。",
          ),
          @html.div(class="tools backup-actions", [
            @html.button(
              id="backup-download",
              class="primary",
              on_click=emit(BackupDownload),
              "备份本地记录",
            ),
          ]),
        ]),
        @html.section(class="backup-panel backup-import-panel", [
          @html.h2("导入备份"),
          @html.p(
            "选择本地 JSON 文件，先只读解析与校验；确认前不会修改已有存储。",
          ),
          @html.div(class="tools backup-actions", [
            @html.button(
              id="backup-choose",
              class="secondary",
              on_click=emit(BackupChoose),
              "选择备份文件",
            ),
          ]),
        ]),
      ]),
      ..if model.notice.is_empty() {
        []
      } else {
        [
          @html.p(
            id="backup-notice",
            class="notice",
            attrs=@html.Attrs::build().role("status"),
            model.notice,
          ),
        ]
      },
      ..if model.error.is_empty() {
        []
      } else {
        [
          @html.p(
            id="backup-error",
            class="backup-alert",
            attrs=@html.Attrs::build().role("alert"),
            model.error,
          ),
        ]
      },
      ..match model.preview {
        Some(preview) => backup_preview_view(preview, model.file_name, emit)
        None => []
      },
      ..match model.result {
        Some(result) => [backup_result_view(result, emit)]
        None => []
      },
      ..backup_imported_view(model.imported, emit),
    ],
  )
}

///|
fn backup_page() -> @rabbita.Val[@rabbita.Html] {
  let initial : BackupModel = {
    preview: None,
    file_name: "",
    result: None,
    error: "",
    notice: "",
    imported: backup_imported_records(backup_local_store()),
  }
  let (state, emit) = @rabbita.create_state(initial, update=(model, msg, emit) => {
    backup_update(model, msg, emit)
  })
  state.view(model => backup_page_view(model, emit))
}
