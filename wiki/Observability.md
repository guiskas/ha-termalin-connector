# 4. Observabilidad y estabilidad / Observability and stability

[← Wiki](README.md) · [Seguridad / Security](Security.md) · [Pruebas / Testing](../TESTING.md)

## Español

**HAOS-023-STABILITY-002 — cierre documental y diseño para una posible 0.2.4.** Revisión de fuentes 28/12/2026. La versión publicada sigue siendo 0.2.3 experimental; esta página es una propuesta, no una funcionalidad implementada ni una nueva versión.

### Punto de partida

El control final de la observación de 48 horas fue satisfactorio: conservó nombre, identidad, marca de arranque, token vacío y protección. El resumen comunica 48/48 éxitos; se recuperaron 25/48 registros de ejecución y solo el resultado técnico individual completo del último control. Los logs se comunicaron disponibles en 3/48 controles y vacíos desde el cuarto. No se conoce la causa de su ausencia ni se puede excluir un corte breve, reinicio del agente o error entre muestras. La RAM y CPU máximas comunicadas fueron 7,08 MiB y 0,09 %; no son máximos de monitorización continua. Véase [evidencia y límites](../TESTING.md#haos-023-stability-001--48-hour-observation-closed-2026-12-28).

Revisión estática de 0.2.3: el [script de arranque](../termalin/init.sh) registra estados básicos y sustituye su proceso mediante `exec su-exec` al lanzar el agente oficial. No conserva un historial de eventos propio ni conoce por sí mismo el estado vivo del túnel. [CI](../.github/workflows/ci.yml) comprueba ambas arquitecturas, el binario fijado, el arranque y la reutilización de identidad en aislamiento; no reconstruye las 48 muestras ni prueba la retención del Supervisor en HAOS real.

### Diseño propuesto

1. **Primero, un observador externo opcional**, ejecutado fuera de HAOS en un entorno autorizado y con acceso de solo lectura restringido. No requiere cambiar la app 0.2.3, ni instalar elementos en HAOS; no se ha desplegado. El observador registra un resultado por franja programada, incluso cuando no puede conectar; si el propio observador no se ejecuta, el resumen marca la franja como ausente. El registro privado no depende de la retención del historial de automatizaciones ni de los logs del contenedor.
2. **Datos mínimos permitidos:** versión de esquema, número de franja, hora UTC prevista y efectiva, duración y código de salida (o nulo), conectividad, estado de HAOS/Connector/SSH, versiones, CPU y RAM en bytes, arranque/protección/watchdog/habilitado, clasificación y token vacío como booleano. Comparar nombre, ID y marca de arranque con una línea base privada; conservar solo coincidencia/cambio/desconocido en el registro exportable. No guardar tokens, nombres o IDs personales, IP, usuario, claves, configuración completa, cadenas CA ni líneas de logs.
3. **Separar estados:** `PASS` = lectura completa y verificaciones esperadas correctas; `FAIL` = desviación comprobada; `UNREACHABLE` = intento sin conexión; `PARTIAL` = lectura incompleta; `MISSING` = sin registro de la franja. Un intento inaccesible no identifica por sí mismo la causa. Para logs, distinguir `available`, `empty`, `error` y `not_checked`; los recuentos se limitan a líneas reconocidas de la ventana disponible. Si no hay evidencia suficiente, usar nulo/desconocido, nunca cero inventado. Un SSH correcto confirma un instante, no la continuidad del túnel.
4. **Persistencia acotada propuesta:** registro estructurado local del observador, no publicado, directorio 0700 y archivo 0600; un único escritor o bloqueo, escritura atómica con sincronización del archivo y directorio donde sea soportada. Retención máxima de 7 días, 512 registros y 512 KiB (primer límite alcanzado); marcar rotaciones, pérdida de cobertura y errores de escritura; exportar resumen antes del vencimiento. No guardar logs crudos como solución. Validar entradas mediante lista de campos y valores permitidos, evitando texto arbitrario o salida de error sin filtrar. No realizar envíos de telemetría adicionales.
5. **Una posible 0.2.4, solo después de validar el observador:** evaluar un estado mínimo de ciclo de vida generado por el wrapper (inicio, deshabilitado, reutilización de identidad, error tipificado y entrega al agente), con fecha UTC y códigos fijos, separado del directorio de identidad, escrito con permisos restrictivos y límites de retención. No afirmar que la entrega al agente demuestra conexión. El seguimiento del túnel solo sería admisible con una interfaz del agente documentada y verificada; en su ausencia, permanecerá desconocido. No interceptar ni ocultar la salida oficial necesaria para el registro/CA, añadir un supervisor de procesos ni cambiar propagación de señales, salida o watchdog sin pruebas explícitas. Ningún cambio de permisos de SSH, rol Supervisor, puertos, Docker, red del host, identidad o agente fijado se presupone.

### Protocolo de aceptación (pendiente)

| ID | Prueba propuesta | Criterio |
| --- | --- | --- |
| OBS-001 | 48 franjas sintéticas más línea base y muestra adicional | 48 franjas independientes; iniciales separadas, sin doble conteo ni sumar reintentos. |
| OBS-002 | Éxito, desviación, fallo SSH, timeout, datos parciales y franja perdida | Clasificación diferenciada y ningún resultado exitoso inventado; error de logs separado del estado técnico. |
| OBS-003 | Formato, secretos sintéticos, controles y cadenas desconocidas | Solo campos permitidos, nulos correctos, cero secretos/identificadores/raw logs en registros, errores y exportaciones del observador. |
| OBS-004 | Rotación, reinicio del observador, falta de espacio, escritura interrumpida y concurrencia | Recuperación de registros válidos, sin duplicados ni archivos parciales, límites respetados, pérdidas señaladas; el servicio observado nunca se modifica. |
| OBS-005 | Logs vacíos, truncados, repetidos o rotados y orden temporal | Disponibilidad/retención explícitas; eventos deduplicados solo cuando exista identificación fiable, sin inferir continuidad. |
| OBS-006 | Regresión de 0.2.3 si se modifica wrapper | CI AMD64/ARM64, UID/GID 10001, identidad intacta, sin credenciales Supervisor en agente, flujo CA intacto, señales/exit status y arranque conservados; probar OFF y fallos de observabilidad. |
| OBS-007 | Piloto autorizado en entorno de pruebas, no en producción por defecto | Serie completa de registros de las 48 franjas; para PASS operativo completo, 48/48 lecturas válidas sin desviación y resultado final coherente. Fallos o ausencias quedan documentados y requieren revisión; informar máximos únicamente sobre datos disponibles. |

Calcular cobertura de registros y cobertura técnica por separado sobre las 48 franjas; informar PASS, FAIL, UNREACHABLE, PARTIAL y MISSING, además de cobertura de logs. Un registro completado por el planificador no sustituye evidencia técnica. El ensayo no es un SLA ni una auditoría de seguridad. Las pruebas de desconexión forzada, actualización, reinicio, registro nuevo y rollback se reservan a laboratorio o autorización posterior. No se debe desinstalar ni copiar una identidad existente para revertir. No se aprobará publicación estable por el mero cierre documental: quedan pendientes HAOS ARM64 físico, registro real nuevo, verificación visual y las pruebas anteriores.

## English

**HAOS-023-STABILITY-002 — documentation closure and design for a possible 0.2.4.** Source review: 28 December 2026. Published version remains experimental 0.2.3. Nothing in this proposal is implemented or released.

### Starting point

The final 48-hour check passed with the same name, identity and boot marker, empty token and protection enabled. The summary reports 48/48 successes, but only 25/48 execution records and the final full technical result were directly reviewable. Logs were reported available at 3/48 checks and empty from the fourth. The cause is unknown; brief outages, agent restarts or errors between samples cannot be excluded. Reported maxima were 7.08 MiB RAM and 0.09% CPU, not continuous maxima. See [evidence and limitations](../TESTING.md#haos-023-stability-001--48-hour-observation-closed-2026-12-28).

Static review: [init.sh](../termalin/init.sh) logs basic startup states and uses `exec su-exec` to hand off to the official agent. It has no separate event history or live tunnel state. [CI](../.github/workflows/ci.yml) exercises both architectures, pinned agent, isolated startup and identity reuse; it does not reconstruct the hourly samples or validate real Supervisor retention.

### Proposed design

- **Optional external observer first**, outside HAOS in an authorized environment with restricted read-only access. No change or installation is required on the observed HAOS for this design. Record an outcome for each scheduled slot, including inaccessible attempts; report an unrecorded slot as missing. Keep the private journal independent of automation history and container log retention.
- **Minimal structured data:** schema version, slot, planned/actual UTC, duration and exit code (nullable), connectivity, HAOS/Connector/SSH status and versions, CPU and RAM bytes, boot/protection/watchdog/enabled, rating and token-empty boolean. Compare name/ID/boot marker to a private baseline; store only match/change/unknown in exportable records. Never store real tokens, personal names/IDs, IPs, SSH users, keys, complete configuration, CA lines or raw logs.
- **Outcome semantics:** `PASS` = complete successful read and expected checks; `FAIL` = confirmed deviation; `UNREACHABLE` = failed connection attempt; `PARTIAL` = incomplete read; `MISSING` = no record. Separate log status (`available`, `empty`, `error`, `not_checked`). Count only recognized events within the available window; unknown is null, not zero. Successful SSH at one instant does not establish tunnel continuity or cause of a failure.
- **Proposed bounded private journal:** directory 0700/file 0600, single writer or locking, atomic writes with file/directory synchronization where supported. Maximum 7 days, 512 records or 512 KiB, whichever limit is reached first; report rotations, lost coverage and write failures. Export summary before expiry. Validate allowlisted fields and values, do not persist arbitrary error text or raw logs, and do not add telemetry uploads.
- **Possible 0.2.4 only after validating the observer:** consider minimal wrapper lifecycle events (startup, disabled, identity reuse, categorized error, agent handoff) with UTC and fixed codes, separate from identity data and permission/retention bounded. Handoff is not tunnel-up evidence. Track tunnel events only using a verified documented upstream interface; otherwise leave unknown. Do not intercept/hide official enrollment/CA output or introduce a process supervisor or change signal/exit/watchdog behavior without explicit tests. No new SSH privileges, Supervisor roles, ports, Docker access, host networking, identity changes or pinned-agent changes are presumed.

### Proposed acceptance protocol (not run)

| ID | Proposed test | Acceptance |
| --- | --- | --- |
| OBS-001 | 48 synthetic slots plus baseline and extra sample | 48 independent slots; separate initial measurements; no duplicate counting or retries as extra slots. |
| OBS-002 | Success, deviation, SSH failure, timeout, partial/missing data | Correct classifications; no invented success; separate log status. |
| OBS-003 | Schema, synthetic secrets and malformed data | Allowlisted fields, correct nulls, no secrets/identifiers/raw logs in observer records/errors/exports. |
| OBS-004 | Rotation, observer restart, disk-full, interrupted write, concurrency | Valid recovery, no duplicates/partial files, bounded storage, reported loss; no observed-service modification. |
| OBS-005 | Empty/truncated/repeated/rotated logs and timestamps | Explicit availability and retention; deduplicate events only with reliable identifiers; no continuity inference. |
| OBS-006 | 0.2.3 regression if wrapper changes | Native AMD64/ARM64 CI, UID/GID 10001, preserved identity, no Supervisor credentials in agent, intact CA flow, signal/exit and startup behavior; test disabled and observation failures. |
| OBS-007 | Authorized test-environment pilot, not production by default | Records for all 48 scheduled slots; full operational PASS requires 48/48 valid reads with no deviations and a consistent final state. Report failures/gaps and observed-only maxima. |

Report record coverage and technical coverage separately, outcome counts and log coverage. Scheduler completion is not a technical result. Polling is not an SLA or independent security audit. Forced disconnects, upgrades, reboots, fresh enrollment and rollback require lab isolation or separate authorization. Never uninstall or copy an existing identity to roll back. Physical HAOS ARM64, fresh real enrollment, visual artwork confirmation and these planned tests remain pending before stable-release evaluation.

[← Wiki](README.md)
