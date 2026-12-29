///|
/// Injectable storage adapter for backup import/export. The browser adapter
/// uses localStorage; tests and the history center can supply any map-backed
/// or database-backed implementation. `write` must not be trusted to succeed:
/// quota failures return false and the commit rolls back its own writes.
pub struct BackupStore {
  keys : () -> Array[String]
  read : (String) -> String?
  write : (String, String) -> Bool
  remove : (String) -> Bool
}

///|
fn backup_store_read(store : BackupStore, key : String) -> String? {
  (store.read)(key)
}

///|
fn backup_store_write(
  store : BackupStore,
  key : String,
  value : String,
) -> Bool {
  (store.write)(key, value)
}

///|
fn backup_store_remove(store : BackupStore, key : String) -> Bool {
  (store.remove)(key)
}

///|
fn backup_store_keys(store : BackupStore) -> Array[String] {
  (store.keys)()
}

///|
pub fn backup_memory_store(initial : Array[(String, String)]) -> BackupStore {
  let data : Map[String, String] = Map([])
  for (key, value) in initial {
    data[key] = value
  }
  {
    keys: () => {
      let keys = data.keys().collect()
      keys.sort()
      keys
    },
    read: key => data.get(key),
    write: (key, value) => {
      data[key] = value
      true
    },
    remove: key => {
      data.remove(key)
      true
    },
  }
}

///|
pub fn backup_store_failing_at(
  inner : BackupStore,
  fail_at_write : Int32,
) -> BackupStore {
  let mut writes = 0
  {
    keys: () => (inner.keys)(),
    read: key => (inner.read)(key),
    write: (key, value) => {
      writes += 1
      if writes == fail_at_write {
        false
      } else {
        (inner.write)(key, value)
      }
    },
    remove: key => (inner.remove)(key),
  }
}

///|
extern "js" fn backup_local_keys_json() -> String =
  #| () => {
  #|   try {
  #|     const out = [];
  #|     for (let i = 0; i < localStorage.length; i++) {
  #|       const key = localStorage.key(i);
  #|       if (key !== null) out.push(key);
  #|     }
  #|     return JSON.stringify(out);
  #|   } catch (_) { return '[]'; }
  #| }

///|
extern "js" fn backup_local_read(key : String) -> String =
  #| key => {
  #|   try {
  #|     const value = localStorage.getItem(key);
  #|     return value === null ? '' : value;
  #|   } catch (_) { return ''; }
  #| }

///|
extern "js" fn backup_local_write(key : String, value : String) -> Bool =
  #| (key, value) => { try { localStorage.setItem(key, value); return true; } catch (_) { return false; } }

///|
extern "js" fn backup_local_remove(key : String) -> Bool =
  #| key => { try { localStorage.removeItem(key); return true; } catch (_) { return false; } }

///|
extern "js" fn backup_now_iso_js() -> String = "() => new Date().toISOString()"

///|
pub fn backup_now_iso() -> String {
  backup_now_iso_js()
}

///|
fn backup_local_keys() -> Array[String] {
  let parsed = @json.parse(backup_local_keys_json()) catch {
    _ => Json::array([])
  }
  match parsed {
    Json::Array(items) => {
      let keys : Array[String] = []
      for item in items {
        if item is Json::String(text) {
          keys.push(text)
        }
      }
      keys
    }
    _ => []
  }
}

///|
pub fn backup_local_store() -> BackupStore {
  {
    keys: () => backup_local_keys(),
    read: key => {
      let raw = backup_local_read(key)
      if raw.is_empty() {
        None
      } else {
        Some(raw)
      }
    },
    write: (key, value) => backup_local_write(key, value),
    remove: key => backup_local_remove(key),
  }
}
