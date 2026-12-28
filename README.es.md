# Termalin Connector for Home Assistant

[Wiki del proyecto](wiki/README.md) · [English](README.md)

Aplicación comunitaria no oficial para ejecutar [Termalin](https://termal.in) Connector en Home Assistant OS. Ha superado las compilaciones nativas y las pruebas Docker sin conexión en AMD64 y ARM64 (`aarch64`), sin publicar puertos ni necesitar acceso a Docker desde el complemento. La versión pública 0.2.1 ha superado la instalación desde GitHub, detección SSH automática, registro real en Termalin, ejecución de comandos mediante MCP y reconexión con la misma identidad tras borrar el token en HAOS AMD64 18.4. También se ha validado el inicio automático opcional mediante un reinicio completo de HAOS: la misma identidad se reconectó sin token ni inicio manual. La ejecución real en HAOS ARM64 sigue pendiente. Consulta [GitHub Actions (0.2.1)](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860528785).

La versión 0.2.2 añade un nombre visible configurable para los nuevos registros en Termalin (HAOS por defecto). La actualización real desde 0.2.1 en HAOS AMD64 físico conservó el nombre personalizado, la identidad, el token vacío y el ajuste de inicio automático. El túnel saliente y los comandos SSH/MCP funcionaron tras actualizar, con el modo de protección activo. Las [pruebas nativas de 0.2.2](https://github.com/guiskas/ha-termalin-connector/actions/runs/51875263857) superaron 59 comprobaciones en cada arquitectura. El reinicio completo se validó también en 0.2.2: el mismo nombre e identidad volvieron a conectarse sin token ni inicio manual (49 segundos de desconexión observada), y los comandos SSH/MCP funcionaron. Quedan pendientes el registro nuevo con 0.2.2 y la instalación en HAOS ARM64 físico.

**Versión experimental actual: 0.2.3.** Nuevo icono y logotipo adaptados con permiso de Termalin; el código sigue siendo independiente y comunitario. Véase [condiciones de uso de marca](BRANDING.md).

En la 0.2.3 se ha validado la instalación existente en HAOS AMD64 físico: nombre e identidad conservados, token vacío, acceso SSH/MCP con protección activa y reconexión autónoma tras un reinicio completo (aproximadamente 55 segundos de desconexión observada). Las [pruebas nativas AMD64/ARM64](https://github.com/guiskas/ha-termalin-connector/actions/runs/51986953974) han finalizado correctamente. La observación de estabilidad de 48 horas finalizó el 28/12/2026: el control final fue satisfactorio, con la misma identidad y marca de arranque, SSH protegido y token vacío. El resumen de cierre informa de 48/48 comprobaciones operativas satisfactorias, pero solo son directamente revisables 25 registros de ejecución y el resultado técnico completo final; los logs históricos son incompletos. No acredita disponibilidad continua. Siguen pendientes HAOS ARM64 físico y un nuevo registro real. Véase [detalle de pruebas](TESTING.md).

El [plan de observabilidad](wiki/Observability.md#español) propone conservar registros privados y acotados de comprobaciones correctas, fallidas y ausentes en futuras pruebas (HAOS-023-STABILITY-002). Es solo documentación: aún no se ha implementado ni publicado una 0.2.4.

## Instalación

**Importante: borra el token de un solo uso tras el registro, reinicia el complemento y comprueba que la misma identidad vuelve a conectar.**

Añade `https://github.com/guiskas/ha-termalin-connector` en **Ajustes → Aplicaciones → Instalar aplicación → Repositorios**. Instala Termalin Connector for Home Assistant y consulta la pestaña Documentación.

El Connector está desactivado por defecto. Desde 0.2.1, el modo auto detecta Terminal & SSH o Advanced SSH & Web Terminal y el puerto habilitado, si hay una única aplicación compatible iniciada. Deja vacío el destino para detección automática o indica host:puerto manualmente (22 si omites el puerto). Introduce el usuario SSH exacto y el token o URL de registro, activa el Connector e inícialo. El registro comprueba el protocolo SSH antes de consumir el token. El usuario sigue siendo manual porque Supervisor protege las opciones de otras aplicaciones. No se instalan ni arrancan otras aplicaciones automáticamente. Una vez registrado, limpia el token. Antes de otorgar acceso SSH añade solo la línea CA de certificado que aparece en el registro, conserva las claves previas y limita el acceso en Termalin. No desactives la protección de Home Assistant.

La identidad y las copias de seguridad pueden contener información sensible. No las publiques. No se migran automáticamente identidades desde otra instalación local. El inicio automático es opcional; se habilita desde Supervisor.

## Actualizaciones del agente

El agente está fijado a Termalin Connector 0.2.13 mediante un digest de imagen multi-arquitectura revisado. Las nuevas versiones del agente llegarán cuando el proyecto comunitario publique una actualización del complemento y la instales (o actives la actualización automática de aplicaciones en Home Assistant). El agente no se actualiza por separado dentro del contenedor.

Consulta la [documentación completa](termalin/DOCS.md) y el [estado de las pruebas](TESTING.md). Proyecto independiente creado por [guiskas](https://github.com/guiskas).

## Desarrollo asistido por inteligencia artificial

Este complemento se ha desarrollado con la ayuda de ChatGPT, de OpenAI, en la implementación, la documentación, la preparación de pruebas y la resolución de problemas. El proyecto está dirigido y mantenido por su creador humano, y el código publicado y los resultados de las pruebas se someten a revisión y verificación. El uso de IA no garantiza la corrección ni la seguridad del software.
