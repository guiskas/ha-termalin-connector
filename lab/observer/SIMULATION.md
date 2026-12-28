# HAOS-024-OBS-002 — simulated adapter and UTC tick scheduler

**Offline experiment / Solo laboratorio.** This phase adds a fixture adapter and a finite, manually driven scheduler to OBS-001. It does not read an actual Supervisor, connect to Termalin, run shell commands, install a cron job, create an automation, modify HAOS, or release 0.2.4.

## Reproduce

From this directory:

```sh
python3 -m unittest -v test_observer test_sim_adapter
```

Validated on Linux x86_64, Python 3.12.16: 25 existing journal tests + 28 new synthetic tests = 53/53. The new suite includes a full simulated 48-slot campaign (50 records including baseline and extra), a restart with missed slots and a recorded first failure, and reference/clock/storage fault scenarios. No real-time 48-hour run or physical ARM64 testing was done. ENOSPC and EIO are simulated, not a physical disk/power-failure test.

## Fixture contract

The trusted in-memory callable returns a structured dictionary. The synthetic example is `fixture()` in `test_sim_adapter.py`; no actual transport is provided. Shape:

- `transport`, `exit_code`, `duration_ms`: typed transport result, nullable exit/duration. Explicit connection failure/timeout -> UNREACHABLE; command timeout, nonzero exit, unknown/other exception -> PARTIAL. A failed read discards stale metric, identity and log values.
- `inventory`: current online boolean, name and UUID. Offline/missing inventory gives unknown name/identity comparisons even on a successful command. `host`: architecture, HAOS/Core/Supervisor versions, state and integer boot marker. `connector`, `ssh`, `stats`: fields named in FIELD_MAP. Connector token status must be a boolean already computed by the future read-only adapter **on the target**; never use or infer it from a token value. Raw token fields, addresses, SSH users, exception strings and unknown fields are ignored.
- `logs`: typed status, window and allowlisted counts; optional agent_version only from an available window. No raw log parsing, no event deduplication without reliable evidence, no continuous-tunnel assertion. The journal's known/unknown/deviation policy and fixed experimental AMD64 0.2.3 reference profile are unchanged.
- Names are bounded, printable and compared exactly, UUIDs canonicalized, boot markers strictly positive integers. Missing/invalid values produce unknown, not a match. A known mismatch after successful read yields FAIL. This assumes a trustworthy adapter associates the inventory and read with the same authorized target; the simulator cannot authenticate remote identity.

## Explicit baseline and private recovery

Before the first UTC slot, `capture_baseline()` must be called explicitly and pass the reference profile. Failed or incomplete baseline is rejected (not pinned or journaled); an initial extra observation may then be taken with `capture_extra(index)`. The first accepted baseline pins three HMAC-SHA256 tags (name, identity, boot), domain-separated by field and campaign, with a separate envelope MAC. The 32-byte key is provided by the caller in memory, not loaded from a file/environment or written by the simulator. The test key is a **synthetic fixture only**. Never reuse it in a real environment. The separate `reference.json` (0600) is authenticated private pseudonymous state, not anonymized public data; it is not included in the exported journal. No raw reference values or key are persisted or returned. Use a dedicated owned 0700 directory under a trusted local parent. Loss of the key, a bad MAC, wrong campaign, missing reference with a prior baseline, or invalid file mode fails closed. A trusted local actor with the key could construct another reference; this is not protection against such an actor or a compromised caller.

Reference creation uses a separate atomic write with fsync. Pin first, then commit the baseline journal record; if interrupted between them, explicitly re-present the *same* private baseline and key before the first slot. Never overwrite or silently re-pin a changed reference. A post-replace fsync error is uncertain; inspect/restart with the same key/reference before explicitly attempting recovery. No automatic retry. Reference and scheduler lock remain as private campaign metadata until authorized cleanup; journal retention applies to the evidence file, not to this separate metadata. Real key provisioning, custody, revocation and cleanup need a later design review. No encryption-at-rest or general security certification is claimed.

## Scheduler semantics

`SimulatedScheduler(journal, key, clock, source)` takes an already initialized OBS-001 journal, a trusted 32-byte key, a clock callable returning UTC with second precision, and a fixture callback. No sleep, timer, service or persistent schedule is created. Call `tick()` once at an explicitly supplied time. The scheduler computes the current slot from the journal's UTC start and 1-hour intervals (48 slots in this test). Before start it returns not_due; after the last interval, finished. It polls only the current open slot, never backfills earlier slots. The completed observation must still fall in the same slot; a clock regression or crossing into another slot discards the attempt, without reassigning it. Capture timestamp is the end of the fixture call. A missing slot remains MISSING; an interrupted attempt may be explicitly re-invoked only if still open and uncommitted. A first committed failure is immutable and never replaced. Reopening the campaign with the same key/source/clock uses the durable seen-index, so a recorded slot is skipped before calling the source (even after eviction). Missing/failed retained baseline blocks future ticks.

A separate nonblocking POSIX flock serializes participating scheduler instances and returns busy without collecting if held. The original journal lock still protects commits. The scheduler assumes cooperating writers; do not mix direct journal ingest or external edits with scheduler ingestion. A malicious local process with the same UID is outside the threat model. The injected source can block indefinitely: timeout detection is simulated by typed exceptions, not enforced against a genuine remote process. Real adapter, cancellation/timeout limits, OS-level scheduling and health reporting remain pending. A real unattended pilot requires authorization and integration testing.

## Español

Adaptador simulado con contrato de datos tipificados y comparación privada mediante HMAC de nombre, identidad y marca de arranque. Solo exporta match/changed/unknown. La referencia privada se conserva autenticada en un archivo separado con permisos 0600; la clave de 32 bytes se suministra en memoria y no se guarda. Se rechazan referencias alteradas, claves incorrectas, re-registro de referencia y datos caducados. No se aprende automáticamente una línea base. El reloj UTC se inyecta por prueba: cada llamada explícita a tick evalúa solo la franja abierta, omite franjas ya registradas y no inventa las perdidas; descarta intentos que crucen de franja o retrocedan en el reloj. Las conexiones/timeout son simulados, no hay transporte ni automatización real. Un cierre totalmente satisfactorio de 48 franjas en laboratorio no prueba disponibilidad de HAOS ni sustituye la prueba histórica. El custodio de clave, adaptador real, límites de tiempo y programación productiva quedan pendientes, así como OBS-006/007 y ARM64 físico.
