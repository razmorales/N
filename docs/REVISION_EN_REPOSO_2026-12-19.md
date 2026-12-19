# Revisión automática de N durante el reposo

Fecha: 19 de diciembre de 2026.

## Comportamiento instalado

La opción **Revisarme automáticamente cuando esté libre** queda activada por defecto. N inicia la revisión sin pulsar botones cuando lleva cinco minutos sin actividad en su interfaz, no está ejecutando otro trabajo, no tiene tareas activas o en espera, no hay borradores pendientes y no hay diálogos abiertos. Espera al menos 24 horas para iniciar otro ciclo nuevo y conserva ese plazo entre reinicios.

La revisión se ejecuta mientras N esté abierto. Usa un solo agente y únicamente la IA gratuita en línea ya seleccionada; no cambia a servicios de pago ni carga un modelo local. Si el modo seleccionado es Local, la revisión de fondo espera y conserva esa elección. Puedes desactivar la opción desde Mejorar N.

El control reutiliza el sondeo ligero de la ventana. Antes del siguiente plazo ni siquiera vuelve a leer la configuración de conexión. No hay un temporizador adicional que consulte servicios de red ni un servicio que funcione con N cerrado.

Si escribes, pulsas un control o desactivas la opción mientras trabaja, se solicita pausar el ciclo. Una solicitud de red en curso puede tardar hasta su tiempo de espera en terminar; no se descarta el texto pendiente. Si el servicio comunica disponibilidad o el usuario interrumpe, se conserva el ciclo y se espera al menos una hora antes de reintentarlo; máximo tres intentos por ciclo. Un error sin plazo conocido no provoca un bucle de consultas. Las cuotas y los límites siguen aplicándose.

## Pruebas, respaldo y reinicio

Se conserva el ciclo ya existente: N inspecciona módulos de texto, actividad y métricas, elige un hallazgo, genera una regresión que debe fallar primero y la mantiene protegida mientras corrige. Deben aprobar la regresión y las pruebas originales sobre las versiones exactas antes de aplicar con respaldo. La revisión automática no puede modificar sus permisos, conexiones, programación o ejecutor.

Tras aplicar una mejora, N guarda los mensajes pendientes, el objetivo, el historial reciente, la pestaña y el trabajo guardado en datos privados, libera el bloqueo de instancia y vuelve a ejecutar `main.py`. La nueva instancia recupera esos datos. Si una carpeta fue reemplazada, no reutiliza su autorización y solicita elegirla de nuevo. Cerrar N o pedir su terminación tiene prioridad: no vuelve a abrirse por su cuenta.

## Prueba real sin botón

Se utilizó el sondeo real de la interfaz, no la función del botón. Para no esperar cinco minutos durante la prueba se adelantó **solo el contador de inactividad**; no se alteró la cuota del proveedor ni se asignó un fallo al modelo.

El control inició el ciclo por sí solo. N eligió mejorar `n_core.activity.recovered`: un trabajo simulado con una tarea sin `status` provocaba `KeyError` al recuperarse. Escribió una regresión que falló en la copia original, cambió el acceso por una lectura tolerante y mantuvo idéntica esa prueba. Se verificó y aplicó con respaldo. Es una mejora de tolerancia a ese registro incompleto; no garantiza que cualquier entrada arbitraria sea válida.

El flujo de la interfaz solicitó el reinicio y recuperó el historial de prueba; la programación persistente impidió un segundo ciclo inmediato. Una prueba adicional con un proceso real confirmó `execv` a `main.py`, recuperación del texto, instancia única, bloqueo liberado y cierre sin relanzamiento.

Codex implementó la programación, prioridad, recuperación y pruebas de integración. N eligió el problema y escribió su corrección y regresión; Codex no retocó esos dos cambios.

## Resultados

- Regresión: falló primero con `KeyError: status`; aprobó después, sin editarla.
- Verificación original aislada: 179 pruebas aprobadas y 21 omitidas por el entorno gráfico o componentes disponibles.
- Verificación de la copia aislada: 180 aprobadas y 21 omitidas.
- Suite final con pantalla virtual: **202 pruebas aprobadas, sin omisiones** ([salida](validacion_revision_en_reposo.txt)).
- Comprobaciones de programación: reposo, prioridad del usuario, borradores, diálogos, modo local, cuota, espera mínima, tres intentos, desactivación persistente, estado corrupto y plazo diario conservado tras reinicios.
- Comprobaciones de reinicio: textos e historial conservados, instancia única y prioridad del cierre del usuario.

El ciclo real de interfaz tardó **20.28 segundos** y el proceso de la prueba alcanzó **60.30 MiB de RSS**, con **1.50 s de CPU propia**. Incluye la interfaz y el ciclo, pero no representa el consumo total de la computadora, del servicio remoto ni de todos los procesos aislados. Las pruebas finales adicionales y la comprobación separada del reinicio no están incluidas en ese tiempo.

Se usaron únicamente las conexiones gratuitas existentes. No se activaron pagos, no se compraron créditos ni se descargaron modelos. Una prueba aprobada no garantiza que toda automejora futura sea correcta. Los límites de recursos y cuotas se mantienen.
