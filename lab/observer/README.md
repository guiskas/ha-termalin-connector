# HAOS-024-OBS-001 — experimental evidence journal

**Laboratory only / Solo laboratorio.** This is an external, offline journal prototype, not an installed add-on, scheduler, SSH/MCP adapter, telemetry service or version 0.2.4. No HAOS or Termalin connections are made. It uses Python 3.10+ standard library and local POSIX storage; validated on Linux x86_64 with Python 3.12.16. Windows is not supported by this prototype. ARM64 execution has not been tested.

**OBS-002 follow-up:** the [simulated adapter and manually driven UTC scheduler](SIMULATION.md) have since been added on the derived laboratory branch. The journal itself is unchanged, with no live transport or deployment. The OBS-002 documentation records its two-module suite.

**OBS-003 follow-up:** see [bounded local fixture runner and custody/scheduling proposal](ROBUSTNESS.md). The three-module suite now includes real local process deadline/cancellation tests; no live adapter or scheduling.

**OBS-004 follow-up:** see [candidate target-side projection and manual authorization gate](INTEGRATION.md). The four-module suite exercises jq using synthetic data only; no live adapter, server preflight or authorization.

**OBS-005 follow-up:** see [bounded full local collector rehearsal](COLLECTOR.md). The five-module suite uses a fixed synthetic HA CLI and real local jq, never the live HA CLI or Termalin.

## Run tests

From this directory:

```sh
python3 -m unittest -v test_observer test_sim_adapter test_bounded_adapter test_integration_contract test_collector_lab
```

All inputs are synthetic, including resource measurements. Tests cover OBS-001–005 in the [design](../../wiki/Observability.md), not OBS-006/007. No production service is needed. A CLI smoke test was additionally run with a disposable directory.

## Interface and trust boundary

`observer.py --directory PRIVATE_DIR init --start YYYY-MM-DDTHH:MM:SSZ --slots 48` initializes one campaign. Use a dedicated, user-owned directory under a trusted local parent. It must not be shared with another application; an existing journal is never reset. The first hourly slot starts at the given UTC instant. The next 47 start hourly. The trusted external caller would provide one JSON observation via stdin:

```text
observer.py --directory PRIVATE_DIR ingest
observer.py --directory PRIVATE_DIR summary
observer.py --directory PRIVATE_DIR export
```

Call through `python3`. Output is JSON; the last command emits only the locally retained, normalized records and summary. Keep exports private as well; do not commit journal files. There is deliberately **no actual collector or cron configuration**. A future adapter must derive typed fields from restricted read-only commands and compare identity/name/boot markers against its private baseline; it must not transmit those raw values. The journal cannot authenticate a caller's measurements or verify a remote host.

Input pairs are defined by `sample()` in the tests. Required envelope: `kind` = slot/baseline/extra; `index` = 1..48 for this campaign, 0 for baseline, 1..16 for extra; `observed_utc` with second precision and Z suffix; duration_ms; transport; nullable exit_code; fields; optional logs. Initial measurements must be before the first slot; each hourly observation must be timestamped within its scheduled hour. Late or future samples are rejected, not backfilled. The first committed observation for each slot wins (even failure); retries return duplicate_preserved and do not inflate coverage. A finite seen-key index survives record eviction. Use a new directory for a new campaign.

`EXPECTED` describes the **fixed 0.2.3 AMD64 reference profile** from the prior experiment, not universal expected values for all users. Version/state fields, boolean protection, startup, name/identity/boot match comparisons and metrics must be known, transport connected, command code zero and duration known for a technically complete sample. Agent version is optional if not independently known. Unknown or invalid values become null (or a fixed unknown enum); confirmed deviation from the profile after a successful read yields FAIL, even if other fields are incomplete. Connection failure/connection timeout is UNREACHABLE; a command timeout, nonzero exit, unknown transport or incomplete observation is PARTIAL. MISSING is derived from due slots without retained observations (distinguish never recorded from evicted); future slots are excluded from due counts. A currently open slot may be missing until its observation arrives. Full campaign PASS additionally requires a retained passing baseline and all scheduled slots PASS. No uninterrupted-uptime inference.

Only structured allowlisted input is accepted into the stored record: arbitrary names, addresses, tokens, CA lines, unknown fields and raw output are dropped. Enums, version syntax, numbers and nullable fields are validated. Malformed JSON, duplicate keys, nonfinite constants and overlarge input are rejected without echoing arbitrary text. This is data minimization, not a guarantee against a malicious authorized caller encoding data in valid fields. No raw log parser is included. Each available log window may carry typed event counts and a declared complete/partial/unknown scope; empty/error/not_checked windows have null counts. Overlapping windows are never summed; event_totals stays null without reliable identifiers. Logs have separate coverage and do not assert tunnel state.

## Persistence and limitations

- 0700 directory, 0600 regular journal and lock file, owned by the executing UID. Reject symlinks, hardlinks and unsafe modes for journal/lock. Use a trusted parent and local POSIX filesystem supporting flock, atomic replace and fsync. No production permission changes.
- Exclusive flock protects read-modify-write, one atomic file replacement with file and directory fsync. Interrupted writes before replacement preserve committed data; safe, abandoned temp files are cleaned on next access. Post-replace directory sync failure is reported as WRITE_UNCERTAIN; inspect the journal, do not automatically retry. Corruption or clock rollback fails closed rather than silently resetting the journal.
- Default maximum retention: 7 days, 512 committed records, 512 KiB serialized committed journal, whichever limit is reached first. Pruning happens on successful access/maintenance, **not while the program is idle**. Temporary atomic-write space and lock metadata are additional, and age pruning requires periodic authorized invocation in a future pilot. Seen keys and aggregate eviction counts retain only bounded slot bookkeeping, not old measurements. Always export before expiry. All counters and maxima are based on retained samples, never extrapolated.
- Smaller injected bounds and simulated ENOSPC/IO errors test rotation/failure behavior. No actual disk exhaustion, sudden power loss or HAOS Supervisor retention test was performed.
- No network code, credentials or runtime changes; no guarantee of production safety or independent security audit. Future work: validate an adapter and scheduler in isolation, separately authorize any real pilot; do not alter the wrapper until regression tests and explicit approval.

## Español

Este prototipo solo recibe observaciones sanitizadas de un futuro adaptador externo. No se conecta a Termalin ni HAOS, no crea programaciones y no modifica ningún servicio. Ejecuta las pruebas indicadas arriba. La línea base y los extras son independientes de las franjas; el primer intento registrado se conserva, los reintentos no cuentan dos veces. El perfil esperado es el de referencia AMD64 0.2.3, no una política universal. Los resultados distinguen las cinco categorías, las franjas futuras y la pérdida de cobertura por rotación. Un túnel no puede inferirse de un SSH correcto ni de logs vacíos.

La persistencia usa permisos restrictivos y escritura atómica. Los límites de retención se aplican al acceder al registro, no por un demonio permanente; se necesita una futura programación autorizada. El máximo de 512 KiB se refiere al archivo confirmado, no al espacio transitorio de escritura. Los fallos de espacio y sincronización se simularon. Ni el adaptador real ni las comparaciones de identidad del servidor se han implementado o validado aún; las pruebas OBS-006/007 y ARM64 físico siguen pendientes. Mantener el journal y las exportaciones en privado.
