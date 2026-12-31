///|
test "custom configuration history source is reconstructed from its snapshot" {
  let config = config_test_custom(Single, SessionA)
  let training = single_training(SessionA, science_050_build, config~)
  let trial = history_play_with_cal(
    training.fresh,
    [true, true, true, false, true, true, true],
    training.advance,
    history_cal,
  )
  let raw = history_record(training.storage, trial)
  let base_key = single_storage(SessionA, science_050_build).key()
  let fingerprint = config.fingerprint()
  assert_true(training.storage.key() == base_key + ":cfg:" + fingerprint)
  let source = history_custom_source(base_key, fingerprint, raw).unwrap()
  assert_eq(source.key, training.storage.key())
  assert_eq(source.storage.config_fingerprint, Some(fingerprint))
  assert_eq(source.storage.frequency_cpd, Some(5.0))
  let decoded = history_decode_source(source, raw)
  assert_true(decoded.0 is Some(_))
  let custom_session = history_session_from_trial(
    source,
    "custom",
    "archive",
    raw,
    trial,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  assert_true(custom_session.condition_summary.contains("5 cpd"))
  assert_true(custom_session.config_label.contains(fingerprint))
  assert_true(custom_session.config_label.contains("自定义配置"))
  assert_true(custom_session.config_signature.contains(fingerprint))
  let default_training = single_training(SessionA, science_050_build)
  let default_trial = history_play_with_cal(
    default_training.fresh,
    [true, true, true, false, true, true, true],
    default_training.advance,
    history_cal,
  )
  let default_raw = history_record(default_training.storage, default_trial)
  let default_source = history_source_for_storage(default_training.storage)
  let default_session = history_session_from_trial(
    default_source,
    "default",
    "archive",
    default_raw,
    default_trial,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  assert_true(
    history_comparability_key(custom_session) !=
    history_comparability_key(default_session),
  )
  assert_true(history_config_info(trial).0.contains(fingerprint))
  assert_true(
    history_condition_summary(trial, "single", "single_target_2ifc").contains(
      "5 cpd",
    ),
  )
  // A key whose fingerprint does not match the snapshot is rejected.
  assert_true(history_custom_source(base_key, "wrong-fingerprint", raw) is None)
}

///|
test "backup validation and builder accept custom configurations and archives" {
  let config = config_test_custom(Single, SessionA)
  let training = single_training(SessionA, science_050_build, config~)
  let trial = history_play_with_cal(
    training.fresh,
    [true, true, true, false, true, true, true],
    training.advance,
    history_cal,
  )
  let raw = history_record(training.storage, trial)
  let checkpoint_value = @json.parse(raw)
  match backup_validate_entry(checkpoint_value, None, false) {
    BackupAccepted(validated) =>
      assert_true(validated.storage_key.contains(":cfg:"))
    BackupRejected(_, code, detail) => fail("\{code}: \{detail}")
  }
  let source = history_source_for_storage(training.storage)
  let empty_index : HistoryIndexFile = { schema_version: 1, entries: [], }
  let (_, archive_record) = history_archive_plan(
    empty_index,
    source,
    raw,
    trial,
    1_700_000_000_000.0,
    true,
    None,
    None,
  )
  let store = backup_memory_store([
    (
      history_record_key(archive_record.id),
      @json.to_json(archive_record).stringify(),
    ),
    (training.storage.key(), raw),
    (
      backup_opaque_prefix + "bad1",
      "{\"raw\":\"{not-a-checkpoint}\",\"reason\":\"bad\",\"imported_at\":\"now\"}",
    ),
  ])
  let backup = backup_build_from_store(store, "2026-01-01T00:00:00Z")
  let parsed = @json.parse(backup)
  guard parsed
    is {
      "records": Json::Array(records),
      "quarantine": Json::Array(quarantine),
      ..
    } else {
    fail("unexpected backup document shape")
  }
  assert_eq(records.length(), 1)
  assert_eq(quarantine.length(), 1)
  let empty = backup_memory_store([])
  let preview = backup_preview(backup, empty)
  assert_true(preview.ok)
  assert_true(preview.records.any(record => record.state is BackupImportable))
  assert_true(
    preview.records.any(record => !(record.state is BackupImportable)),
  )
  let committed = backup_commit(
    preview,
    empty,
    imported_at="2026-01-01T00:00:00Z",
  )
  assert_true(committed.ok)
  assert_eq(committed.imported, 1)
  let imported = backup_imported_records(empty)
  assert_eq(imported.length(), 1)
  assert_true(imported[0].valid)
  let keys = backup_store_keys(empty)
  assert_true(keys.any(key => key.has_prefix(backup_history_prefix)))
  assert_false(keys.any(key => key == training.storage.key()))
  let reexport = backup_reexport_stored_key(empty, imported[0].key).unwrap()
  assert_true(reexport.contains("config_fingerprint"))
  assert_true(reexport.contains(config.fingerprint()))
}

///|
test "registry upgrades preserve custom checkpoint and reject conflicting backup metadata" {
  let config = config_test_custom(Single, SessionA)
  let unsupported = single_training(SessionA, science_040_build, config~)
  let forged = history_record(unsupported.storage, unsupported.fresh)
  assert_true(restore_trial(unsupported.storage, forged) is None)
  for build in [science_060_build, science_061_build] {
    let training = single_training(SessionA, build, config~)
    let trial = backup_test_play(training, [true]).stop()
    let raw = history_record(training.storage, trial)
    let key = training.storage.key()
    let source = history_source_by_key_with_raw(key, raw).unwrap()
    assert_eq(source.legacy, build == science_060_build)
    assert_eq(source.storage.frequency_cpd, Some(config.stimulus.frequency_cpd))
    assert_true(restore_trial(source.storage, raw) is Some(_))
    let wrong = single_storage(SessionA, build).key()
    assert_true(restore_trial(single_storage(SessionA, build), raw) is None)
    let store = backup_memory_store([(key, raw), (wrong, raw)])
    let backup = backup_build_from_store(store, "2026-12-31T00:00:00Z")
    let doc = backup_test_parse_object(backup)
    assert_eq(backup_test_child_array(doc, "quarantine").length(), 1)
    let records = backup_test_child_array(doc, "records")
    assert_eq(records.length(), 1)
    let record = backup_test_object_value(records[0])
    let empty = backup_memory_store([])
    let preview = backup_preview(backup, empty)
    assert_eq(backup_commit(preview, empty).imported, 1)
    let imported = backup_imported_records(empty)[0]
    let exported = backup_reexport_stored_key(empty, imported.key).unwrap()
    assert_true(
      backup_test_parse_object(exported).get("checkpoint") ==
      Some(@json.parse(raw)),
    )
    assert_eq(backup_preview(exported, empty).existing, 1)
    record["storage_key"] = @json.to_json(wrong)
    assert_eq(
      backup_preview(backup_test_history_document(records), empty).records[0].code,
      "corrupt_storage_key",
    )
    record["storage_key"] = @json.to_json(key)
    record["config"] = Json::null()
    assert_eq(
      backup_preview(backup_test_history_document(records), empty).records[0].code,
      "corrupt_config",
    )
  }
}

///|
test "history index merge keeps concurrent entries and newest updates" {
  let base : HistoryIndexFile = {
    schema_version: 1,
    entries: [
      {
        id: "a",
        source_key: "k1",
        mode: "single",
        protocol: "single_target_2ifc",
        protocol_version: None,
        kind: "full",
        slot: "a",
        started_at_ms: None,
        ended_at_ms: None,
        archived_at_ms: 1.0,
        updated_at_ms: 1.0,
        status: "completed",
        valid_count: 1,
        invalid_count: 0,
        has_threshold: true,
        threshold_unit: "michelson_ratio",
      },
    ],
  }
  let incoming : HistoryIndexFile = {
    schema_version: 1,
    entries: [
      {
        id: "a",
        source_key: "k1",
        mode: "single",
        protocol: "single_target_2ifc",
        protocol_version: None,
        kind: "full",
        slot: "a",
        started_at_ms: None,
        ended_at_ms: None,
        archived_at_ms: 1.0,
        updated_at_ms: 2.0,
        status: "completed",
        valid_count: 2,
        invalid_count: 0,
        has_threshold: true,
        threshold_unit: "michelson_ratio",
      },
      {
        id: "b",
        source_key: "k2",
        mode: "single",
        protocol: "single_target_2ifc",
        protocol_version: None,
        kind: "full",
        slot: "b",
        started_at_ms: None,
        ended_at_ms: None,
        archived_at_ms: 3.0,
        updated_at_ms: 3.0,
        status: "completed",
        valid_count: 1,
        invalid_count: 0,
        has_threshold: true,
        threshold_unit: "michelson_ratio",
      },
    ],
  }
  let merged = history_merge_index(base, incoming)
  assert_eq(merged.entries.length(), 2)
  let mut a : HistoryIndexEntry? = None
  for entry in merged.entries {
    if entry.id == "a" {
      a = Some(entry)
    }
  }
  let a = a.unwrap()
  assert_eq(a.updated_at_ms, 2.0)
  assert_eq(a.valid_count, 2)
}
