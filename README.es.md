# Termalin Connector for Home Assistant

Aplicación comunitaria no oficial para ejecutar Termalin Connector en Home Assistant OS. Ha superado las compilaciones nativas y las pruebas Docker sin conexión en AMD64 y ARM64 (`aarch64`), sin publicar puertos ni necesitar acceso a Docker desde el complemento. La versión pública 0.2.1 ha superado la instalación desde GitHub, detección SSH automática, registro real en Termalin, ejecución de comandos mediante MCP y reconexión con la misma identidad tras borrar el token en HAOS AMD64 18.4. También se ha validado el inicio automático opcional mediante un reinicio completo de HAOS: la misma identidad se reconectó sin token ni inicio manual. La ejecución real en HAOS ARM64 sigue pendiente. Consulta [GitHub Actions (0.2.1)](https://github.com/guiskas/ha-termalin-connector/actions/runs/51860528785).

La versión 0.2.2 añade un nombre visible configurable para los nuevos registros en Termalin (HAOS por defecto). Los conectores ya registrados conservan su identidad y no se renombran automáticamente.

## Instalación

Añade `https://github.com/guiskas/ha-termalin-connector` en **Ajustes → Aplicaciones → Instalar aplicación → Repositorios**. Instala Termalin Connector for Home Assistant y consulta la pestaña Documentación.

El Connector está desactivado por defecto. Desde 0.2.1, el modo auto detecta Terminal & SSH o Advanced SSH & Web Terminal y el puerto habilitado, si hay una única aplicación compatible iniciada. Deja vacío el destino para detección automática o indica host:puerto manualmente (22 si omites el puerto). Introduce el usuario SSH exacto y el token o URL de registro, activa el Connector e inícialo. El registro comprueba el protocolo SSH antes de consumir el token. El usuario sigue siendo manual porque Supervisor protege las opciones de otras aplicaciones. No se instalan ni arrancan otras aplicaciones automáticamente. Una vez registrado, limpia el token. Antes de otorgar acceso SSH añade solo la línea CA de certificado que aparece en el registro, conserva las claves previas y limita el acceso en Termalin. No desactives la protección de Home Assistant.

La identidad y las copias de seguridad pueden contener información sensible. No las publiques. No se migran automáticamente identidades desde otra instalación local. El inicio automático es opcional; se habilita desde Supervisor.

Consulta la [documentación completa](termalin/DOCS.md) y el [estado de las pruebas](TESTING.md). Proyecto independiente creado por [guiskas](https://github.com/guiskas).
