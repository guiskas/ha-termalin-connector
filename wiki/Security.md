# 3. Seguridad y privacidad / Security and privacy

[← Wiki](README.md) · [Propósito / Purpose](Purpose.md) · [Instalación / Installation](Installation.md)

## Español

### Medidas implementadas

| Medida | Qué aporta y qué no |
| --- | --- |
| Conector desactivado y arranque manual de fábrica | El registro y el inicio requieren una acción del usuario. El arranque automático es opcional. |
| Contenedor sin privilegios adicionales | El complemento no solicita acceso al socket Docker, red del anfitrión, privilegios adicionales ni puertos entrantes propios. Mantén activo el modo de protección. |
| Agente con UID/GID 10001 | El script de inicio usa root dentro del contenedor para preparar los permisos y después ejecuta el agente y la prueba SSH sin root. Esto no limita los permisos del usuario SSH remoto. |
| Supervisor con rol predeterminado | La detección usa consultas GET para estado y puerto de dos aplicaciones conocidas y datos de red; no lee sus opciones privadas ni las instala, inicia o modifica. No solicita rol manager/admin. Las variables de credenciales Supervisor se eliminan antes de ejecutar el agente y la prueba SSH. |
| Preflight antes de registro | Valida entradas y verifica intercambio de claves de host SSH sin autenticar. Un destino inválido o sin handshake bloquea el registro. No verifica la confianza de la CA, la identidad del host ni los permisos finales del usuario. |
| Túnel saliente | El propio Connector no publica puertos entrantes. El servidor SSH separado sí puede tener un puerto local publicado. No lo expongas directamente a Internet. |
| Token tratado como secreto | El campo se enmascara; el script no lo muestra ni lo pasa en los argumentos del proceso del agente (usa su entorno). Supervisor lo guarda en disco y podría incluirlo en backups. Bórralo después del registro. |
| Identidad persistente y permisos restrictivos | `umask 077`, directorio `/data/termalin` con modo 700 y propietario 10001:10001; se rechazan enlaces simbólicos en rutas de identidad comprobadas y estados existentes inaccesibles. Si ya hay identidad, no se intenta un nuevo registro. No afirmamos cifrado en reposo. |
| Dependencias y versiones | El agente oficial 0.2.13 se obtiene de una imagen OCI fijada por digest multiarquitectura. La base Alpine usa etiqueta de versión, no digest. Las actualizaciones del agente se distribuyen mediante nuevas versiones del complemento, no mediante actualización autónoma del agente. |

El código de estas medidas puede revisarse en [config.yaml](../termalin/config.yaml), [init.sh](../termalin/init.sh), [ssh-discovery.sh](../termalin/ssh-discovery.sh), [helpers.sh](../termalin/helpers.sh) y [Dockerfile](../termalin/Dockerfile).

### Límites y responsabilidades

- **Los permisos efectivos los determina SSH.** Una sesión remota puede tener acceso importante a archivos de HA, comandos de Supervisor, dispositivos y automatizaciones. Si autorizas root, el riesgo aumenta. El aislamiento del Connector no convierte la sesión en solo lectura.
- Limita el acceso en Termalin antes de autorizar su CA; usa las restricciones del servidor SSH cuando estén disponibles. Concede únicamente los comandos necesarios y no delegues cambios críticos sin revisar y aprobar su efecto.
- La CA se autoriza de forma explícita para el usuario y principal indicados. No autorices una CA global para todos los usuarios ni desactives protecciones para resolver problemas.
- El servicio externo Termalin recibe la conexión del agente y participa en el acceso remoto. Los datos que permitas consultar mediante SSH/MCP pueden salir de tu entorno local según el uso que hagas del servicio. Consulta las condiciones y políticas de privacidad de [Termalin](https://termal.in) y de las herramientas de IA que conectes. No podemos afirmar cifrado de extremo a extremo, ausencia de registros externos ni privacidad absoluta.
- No compartas tokens, archivos de identidad, claves privadas, registros con datos sensibles ni backups. La configuración de HA y los resultados de comandos también pueden contener secretos.
- Mantén HAOS, las aplicaciones SSH y el Connector actualizados. Revisa las notas de versión y los resultados de CI. Este proyecto experimental no ha publicado resultados de una auditoría de seguridad independiente ni garantiza ausencia de vulnerabilidades.

### ¿Qué se ha comprobado?

| Validación | Estado publicado |
| --- | --- |
| CI nativa AMD64 y ARM64 (0.2.3) | Superada; [ejecución y resultados](https://github.com/guiskas/ha-termalin-connector/actions/runs/51974689909). |
| Registro real, detección SSH y conexión MCP en HAOS AMD64 físico (0.2.1) | Superada. |
| Actualización 0.2.1 → 0.2.2 y conservación de nombre, identidad y token vacío | Superada en HAOS AMD64 físico. |
| Reinicio completo de HAOS 0.2.2 y reconexión automática | Superada: misma identidad y nombre, sin token ni intervención manual; 49 segundos de desconexión observada en esa prueba. |
| 0.2.3 instalada en HAOS AMD64 físico y reinicio completo | Superada: mismo nombre e identidad, token vacío, SSH/MCP y protección activa; aproximadamente 55 segundos de desconexión observada. |
| Instalación, registro y conexión en HAOS ARM64 físico | Pendiente. |
| Registro nuevo real con nombre configurable | Pendiente. |
| Estabilidad durante 48 horas (0.2.3) | Cerrada el 28/12/2026: control final satisfactorio, identidad, marca de arranque y protecciones conservadas. Resumen: 48/48 satisfactorias; revisión directa limitada a 25 registros de ejecución y al resultado técnico final. Logs incompletos; no vigilancia continua. |

Los resultados no constituyen una certificación. Consulta el [registro completo](../TESTING.md) para el alcance exacto de cada prueba; los identificadores y datos privados de la instalación no se publican.

El [plan de observabilidad](Observability.md#español) propone registros privados, acotados y sin secretos, con estados desconocidos explícitos. No está implementado en la 0.2.3; no requiere ampliar permisos ni añadir telemetría como parte del diseño.

### Comunicar una vulnerabilidad

Consulta [SECURITY.md](../SECURITY.md). Informa de forma privada mediante la opción de notificación de vulnerabilidades de GitHub, si está disponible, o contacta con el mantenedor en privado. No incluyas credenciales reales ni configuraciones completas en incidencias públicas. Los problemas del agente o servicio oficial deben comunicarse directamente a Termalin.

## English

### Implemented controls

| Control | What it provides and its limits |
| --- | --- |
| Disabled Connector and manual boot by default | Enrollment and startup require user action. Start on boot is opt-in. |
| Container without added privileges | No Docker socket, host networking, added privileges or inbound ports are requested by the Connector. Keep protection mode enabled. |
| UID/GID 10001 agent | The startup script uses container root for permission setup, then runs the agent and SSH probe unprivileged. This does not restrict remote SSH user privileges. |
| Default Supervisor role | Discovery uses GET requests for state/port of two known apps and network information. It does not read their private options, install, start or modify them. No manager/admin role is requested. Supervisor credential variables are removed before running the probe and agent. |
| Pre-enrollment preflight | Validates inputs and performs SSH host-key exchange without authenticating. Invalid or unreachable SSH targets stop enrollment. Does not verify CA trust, host identity or final user privileges. |
| Outbound tunnel | The Connector itself publishes no inbound port. The separate SSH server may have a locally published port. Do not expose it directly to the internet. |
| Token handled as a secret | UI masks the field; the wrapper does not print it or pass it in agent process arguments (uses environment). Supervisor stores it on disk and backups may contain it. Clear it after enrollment. |
| Persistent identity and restrictive permissions | `umask 077`, `/data/termalin` mode 700 and owner 10001:10001; symlinks in checked identity paths and inaccessible existing state are rejected. An existing identity is reused instead of re-enrolling. No encryption-at-rest claim is made. |
| Versions and dependencies | Official agent 0.2.13 is obtained from a digest-pinned multi-architecture OCI image. Alpine uses a version tag, not a digest. Agent updates are delivered through new app releases rather than autonomous agent updates. |

The controls can be reviewed in [config.yaml](../termalin/config.yaml), [init.sh](../termalin/init.sh), [ssh-discovery.sh](../termalin/ssh-discovery.sh), [helpers.sh](../termalin/helpers.sh) and [Dockerfile](../termalin/Dockerfile).

### Limitations and responsibilities

- **SSH determines effective permissions.** A remote session may have substantial access to HA files, Supervisor commands, devices and automations. Root authorization increases the scope. Connector isolation does not make the session read-only.
- Configure a minimal Termalin access policy before granting CA authorization; use SSH server restrictions where available. Grant only necessary commands and review and approve critical changes.
- Authorize the CA only for the indicated user and principal. Do not configure a global CA for all users or disable protection to troubleshoot.
- The external Termalin service receives the agent connection and participates in remote access. Data you authorize through SSH/MCP may leave your local environment depending on how you use the service. Review [Termalin](https://termal.in) and connected AI tools' privacy policies and terms. We make no claim of end-to-end encryption, absence of external logs or absolute privacy.
- Do not share tokens, identity files, private keys, sensitive logs or backups. HA configuration and command results can also contain secrets.
- Keep HAOS, SSH apps and the Connector updated. Review release notes and CI results. This experimental project has not published an independent security audit and does not guarantee freedom from vulnerabilities.

### What has been tested?

| Validation | Published status |
| --- | --- |
| Native AMD64 and ARM64 CI (0.2.3) | Passed; [run and results](https://github.com/guiskas/ha-termalin-connector/actions/runs/51974689909). |
| Real enrollment, SSH discovery and MCP access on physical AMD64 HAOS (0.2.1) | Passed. |
| 0.2.1 → 0.2.2 update retaining name, identity and empty token | Passed on physical AMD64 HAOS. |
| Full HAOS reboot with 0.2.2 and automatic reconnection | Passed: same name and identity without token or manual intervention; 49 seconds of observed downtime in that test. |
| Installed 0.2.3 on physical AMD64 HAOS and full reboot | Passed: same name and identity, empty token, SSH/MCP and protection enabled; approximately 55 seconds observed offline. |
| Physical ARM64 HAOS installation, enrollment and connection | Pending. |
| Fresh real enrollment with configurable name | Pending. |
| 48-hour stability observation (0.2.3) | Closed 28 December 2026: final control passed, identity, host boot marker and protections retained. Summary reports 48/48 successes; direct review limited to 25 execution records and final technical result. Incomplete logs; not continuous monitoring. |

These results are not a certification. See the [complete test record](../TESTING.md) for scope; private installation data and identifiers are not published.

The [observability plan](Observability.md#english) proposes bounded, private and secret-free records with explicit unknown states. It is not implemented in 0.2.3; the design does not require expanded privileges or added telemetry.

### Reporting vulnerabilities

See [SECURITY.md](../SECURITY.md). Use private vulnerability reporting on GitHub if available, or contact the maintainer privately. Never post real credentials or raw configuration in public issues. Report official agent or service vulnerabilities to Termalin directly.

[← Wiki](README.md)
