# 1. Propósito del proyecto / Project purpose

[← Wiki](README.md) · [Instalación / Installation](Installation.md) · [Seguridad / Security](Security.md)

## Español

### ¿Por qué existe?

El proyecto facilita el uso de [Termalin](https://termal.in) en Home Assistant OS sin instalar software directamente en el sistema anfitrión. Permite administrar y diagnosticar HAOS mediante una conexión SSH autorizada, incluida la ejecución de comandos mediante integraciones compatibles con Termalin/MCP.

El complemento empaqueta el agente oficial en una aplicación gestionada por Supervisor. Conserva su identidad al reiniciar o actualizar, permite detectar un servidor SSH compatible y evita que el usuario tenga que abrir un puerto del Connector en Internet.

### Qué es y qué no es

- Es una aplicación comunitaria independiente, experimental, creada y mantenida por [guiskas](https://github.com/guiskas).
- No es una integración oficial de Termalin ni de Home Assistant, ni una aplicación de HACS.
- Requiere una cuenta de Termalin, acceso autorizado y un servidor SSH separado. No incluye ni instala dicho servidor.
- La conexión depende del servicio externo y de la red. No sustituye a las copias de seguridad ni garantiza disponibilidad permanente.
- El código del complemento se publica bajo [MIT](../LICENSE). El agente oficial de Termalin conserva su licencia propia. La marca y la mascota se utilizan según el [permiso concedido](../BRANDING.md).

### Transparencia sobre la IA

Se ha empleado ChatGPT (OpenAI) como ayuda en la implementación, la documentación, la preparación de pruebas y la resolución de problemas. El proyecto está dirigido y mantenido por su creador humano. El código y los resultados de las pruebas son públicos y revisables. La ayuda de IA no constituye una garantía de corrección ni de seguridad.

## English

### Why this project exists

The project makes it easier to use [Termalin](https://termal.in) on Home Assistant OS without installing software directly on the host. It enables authorized SSH-based administration and diagnostics, including command execution through compatible Termalin/MCP integrations.

The app packages the official agent as a Supervisor-managed app. It preserves enrollment identity across restarts and updates, can discover a supported SSH server, and does not require opening an inbound Connector port to the internet.

### What it is and is not

- An independent, experimental community app created and maintained by [guiskas](https://github.com/guiskas).
- Not an official Termalin or Home Assistant integration, and not a HACS app.
- Requires a Termalin account, authorized access and a separate SSH server; it neither includes nor installs an SSH server.
- Depends on the external service and network. It does not replace backups or guarantee availability.
- The wrapper is published under [MIT](../LICENSE). The official agent retains its own license; the brand and mascot are used according to the [granted permission](../BRANDING.md).

### AI transparency

ChatGPT (OpenAI) assisted with implementation, documentation, test preparation and troubleshooting. The project is directed and maintained by its human creator. Published code and test results are publicly reviewable. AI assistance is not a guarantee of software correctness or security.

## Arquitectura / Architecture

```mermaid
flowchart LR
    U["Usuario / User<br/>IA autorizada / Authorized AI"]
    T["Servicio / Termalin service"]
    subgraph H["Home Assistant OS"]
        V["Supervisor API"]
        subgraph A["Termalin Connector app"]
            W["Inicio / Startup wrapper"]
            C["Termalin agent<br/>UID/GID 10001"]
            D["Identidad / Identity<br/>Persistent app data"]
            W -->|"Launch without Supervisor token"| C
            C <--> D
        end
        S["Servidor SSH separado / Separate SSH server"]
        W -->|"Discovery: GET"| V
        C -->|"SSH"| S
    end
    U -->|"Authorized requests"| T
    C -->|"Outbound tunnel"| T
```

**ES:** El agente inicia un túnel saliente hacia Termalin. Las solicitudes autorizadas llegan por ese túnel y utilizan el servidor SSH configurado. Supervisor solo se consulta para la detección automática; su token no se entrega al agente. El diagrama no implica que todo acceso sea de solo lectura: los permisos efectivos dependen del servidor SSH y de Termalin.

**EN:** The agent initiates an outbound tunnel to Termalin. Authorized requests arrive through that tunnel and use the configured SSH server. Supervisor is queried for automatic discovery; its token is not given to the agent. The diagram does not imply read-only access: effective permissions depend on the SSH server and Termalin.

[Continuar / Continue: installation](Installation.md)
