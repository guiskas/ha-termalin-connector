# 2. Instalación paso a paso / Step-by-step installation

[← Wiki](README.md) · [Propósito / Purpose](Purpose.md) · [Seguridad / Security](Security.md)

## Español

### Antes de empezar

- Home Assistant OS con Supervisor, AMD64 o ARM64 (`aarch64`). No se admiten sistemas de 32 bits.
- Cuenta de [Termalin](https://termal.in/account), conexión a Internet y acceso administrativo a HA para configurar aplicaciones.
- Una copia de seguridad reciente de HAOS, guardada de forma segura.
- Un servidor SSH en funcionamiento. Se detectan automáticamente **Terminal & SSH** y **Advanced SSH & Web Terminal** si tienen un puerto de red habilitado. Un terminal web por sí solo no basta.

### 1. Preparar SSH

Instala y arranca una de las aplicaciones SSH compatibles, si aún no la tienes. Habilita su puerto de red para que el Connector pueda acceder a ella desde HAOS. Mantén el modo de protección activo y limita el acceso a redes de confianza; no redirijas el puerto desde el router hacia Internet. No otorgues nuevos privilegios a la aplicación SSH para instalar este complemento.

Conoce el usuario de inicio de sesión configurado en SSH: no tiene por qué ser `root`. Si solo se puede usar root, comprende el alcance de sus permisos antes de autorizar acceso remoto.

### 2. Instalar el complemento

[![Añadir repositorio a Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fguiskas%2Fha-termalin-connector)

O añade manualmente `https://github.com/guiskas/ha-termalin-connector` en **Ajustes → Aplicaciones → Instalar aplicación → Repositorios**. Instala **Termalin Connector for Home Assistant** y lee su pestaña Documentación. El Connector viene desactivado; no se registra ni inicia automáticamente en una instalación nueva.

### 3. Configurar y registrar

Obtén un token de registro de un solo uso (o la URL de instalación) en tu cuenta de Termalin. No lo compartas.

| Opción | Valor recomendado para empezar |
| --- | --- |
| Habilitar Connector (`enabled`) | Activo cuando estés preparado. |
| Token o URL (`token`) | Token o URL exacta del tipo `https://termal.in/i/<token>`. |
| Nombre (`connector_name`) | HAOS por defecto; personalizable antes del registro. |
| Modo SSH (`ssh_mode`) | Auto. |
| Destino SSH (`target`) | Vacío para detección automática; manual si es necesario (host:puerto). |
| Usuario SSH (`ssh_user`) | Usuario real del servidor SSH. |

Guarda e inicia la aplicación. La configuración no se rellena automáticamente mientras está detenida: el destino detectado aparece en el registro de inicio. Si hay dos servidores compatibles activos con puerto publicado, selecciona manualmente el correcto. Un destino explícito prevalece sobre la detección incluso en modo auto. El puerto predeterminado para un host manual sin puerto es 22; usa `[IPv6]:puerto` si procede.

### 4. Autorizar y probar el acceso

1. Comprueba en el registro el mensaje `[OK] SSH handshake`, el registro en Termalin y `tunnel up`. El handshake solo verifica el protocolo, no la autenticación ni los permisos.
2. En la cuenta de Termalin, selecciona una política de acceso mínima adecuada (preferiblemente comandos de diagnóstico permitidos explícitamente).
3. Añade únicamente la línea exacta `cert-authority,principals=...` que imprime tu Connector a las claves autorizadas del usuario SSH correspondiente, conservando las claves existentes. Aplica la configuración SSH mediante su mecanismo habitual y reinicia esa aplicación si lo necesita. No configures una CA global para todos los usuarios.
4. Prueba desde Termalin un comando de lectura que permita tu política, por ejemplo `hostname` o `ha info`. Un túnel conectado no demuestra por sí solo que funcione el acceso SSH.

### 5. Borrar el token y comprobar persistencia

Borra el token del formulario de HA, guarda y reinicia el Connector. Comprueba que aparece `[OK] Reusing enrolled identity (no token).`, vuelve a aparecer `tunnel up`, y se mantiene el mismo identificador en Termalin. Repite el comando de lectura autorizado. No borres la identidad ni vuelvas a registrar para cambiar el nombre: puedes cambiarlo en los ajustes del Connector existente en Termalin.

### 6. Arranque automático (opcional)

Tras validar lo anterior, activa **Iniciar en el arranque** en el Connector y asegúrate de que el servidor SSH también arranca automáticamente. Mantén `enabled` activado. El watchdog y las actualizaciones automáticas son opciones separadas. Un reinicio completo de HAOS interrumpe automatizaciones y acceso: prográmalo solo cuando sea seguro y verifica identidad, conexión y comandos después.

### Si algo falla o quieres retirarlo

- Sin handshake: comprueba que SSH esté iniciado, su puerto y la conectividad; utiliza destino manual si la detección no es compatible. Puedes comprobar SSH antes del registro dejando el token vacío y activando la aplicación: se detendrá tras el preflight indicando que falta el token.
- Túnel arriba pero comandos fallidos: revisa usuario, claves autorizadas y política de Termalin.
- Identidad existente: cambiar nombre, destino o usuario en el formulario no cambia la inscripción guardada. No copies la identidad a otro equipo ni borres datos para resolver un error.
- Para suspender acceso, detén y deshabilita el Connector. Para retirarlo definitivamente, revoca su autorización en Termalin, elimina solo su línea CA del servidor SSH y aplica el cambio; valora conservar una copia segura antes de desinstalar.

## English

### Prerequisites

- Home Assistant OS with Supervisor, AMD64 or ARM64 (`aarch64`), not 32-bit.
- [Termalin account](https://termal.in/account), internet access and HA app administration access.
- A recent, securely stored HAOS backup.
- A separate running SSH server. Auto discovery supports **Terminal & SSH** and **Advanced SSH & Web Terminal** when their network port is enabled. A web terminal alone is insufficient.

### 1. Prepare SSH

Install and start a supported SSH app if needed. Enable its network port so the Connector can reach it from HAOS. Keep protection mode on, restrict access to trusted networks and do not forward the SSH port from your router to the internet. No extra SSH app privileges are required for installation. Know the actual configured SSH login user; do not assume root. Understand the scope before authorizing a root account.

### 2. Install the app

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fguiskas%2Fha-termalin-connector)

Or add `https://github.com/guiskas/ha-termalin-connector` under **Settings → Apps → Install app → Repositories**. Install **Termalin Connector for Home Assistant** and read its Documentation tab. A new Connector is disabled and does not enroll or start automatically.

### 3. Configure and enroll

Obtain a one-time enrollment token or install URL from your Termalin account. Never share it.

| Option | Suggested initial value |
| --- | --- |
| `enabled` | On when ready. |
| `token` | Token or exact `https://termal.in/i/<token>` URL. |
| `connector_name` | HAOS by default; customize before enrollment. |
| `ssh_mode` | Auto. |
| `target` | Empty for discovery; manual host:port when needed. |
| `ssh_user` | Actual SSH server login user. |

Save and start. Discovery displays its result in the startup log, not in the stopped app's settings. If both supported SSH apps are running with published ports, select the correct target manually. An explicit target overrides auto discovery; a manual host without a port defaults to 22. Use `[IPv6]:port` when appropriate.

### 4. Authorize and test access

1. Check for `[OK] SSH handshake`, enrollment and `tunnel up` in the logs. The handshake checks the SSH protocol, not authentication or permissions.
2. Configure a minimal access policy in Termalin, preferably an explicit diagnostic command allowlist.
3. Add only the exact `cert-authority,principals=...` line printed by your Connector to the corresponding SSH user's authorized keys, retaining existing keys. Apply the SSH app configuration and restart it if necessary. Do not configure a global CA for all users.
4. From Termalin, try an allowed read-only command such as `hostname` or `ha info`. An active tunnel alone does not establish that SSH access works.

### 5. Clear the token and verify persistence

Clear the token in the HA app settings, save and restart the Connector. Check for `[OK] Reusing enrolled identity (no token).`, `tunnel up` and the same connector identifier in Termalin. Repeat the authorized read-only command. Do not delete the identity or re-enroll just to rename: use the existing Connector's Termalin settings.

### 6. Optional start on boot

After successful verification, enable **Start on boot** for the Connector and ensure the SSH server also starts on boot. Keep `enabled` on. Watchdog and automatic updates are separate settings. A full HAOS reboot interrupts automations and access; schedule it only when safe, then verify identity, connection and commands.

### Troubleshooting and removal

- No handshake: check the SSH server, port and connectivity. Use a manual target if discovery is unsupported. To check SSH before enrollment, enable the app with an empty token; it stops after preflight with a missing-token message.
- Tunnel up but commands fail: review SSH username, authorized keys and Termalin policy.
- Existing enrollment: editing name, target or user in the app form does not change saved enrollment. Do not duplicate identities or delete data to fix an error.
- To suspend access, stop and disable the Connector. To remove it permanently, revoke its authorization in Termalin, remove only its CA authorization line from SSH and apply the change. Consider a secure backup before uninstalling.

[Documentación técnica / Technical reference](../termalin/DOCS.md) · [Continuar / Continue: security](Security.md)
