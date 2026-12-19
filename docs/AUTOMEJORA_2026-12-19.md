# Automejora real de N — 19 de diciembre de 2026

**Actualización:** la prueba adicional que quedó pendiente por cuota ya fue retomada, completada y aplicada con respaldo. Véase el [informe de la reanudación](AUTOMEJORA_REANUDADA_2026-12-19.md). Las secciones siguientes conservan los resultados de los intentos iniciales.

N escribió y comprobó una mejora de su propio código con modelos gratuitos de Groq Free. Codex corrigió el motor de trabajo y proporcionó el objetivo y los criterios externos; **no escribió el parche ni las pruebas generadas de esa mejora**. No fue descubrimiento independiente del fallo por N.

## Resultado verificado

El validador web dejaba escapar ValueError con IPv6 mal formado y UnicodeError con un hostname no codificable en IDNA. N corrigió ambos casos para producir Unavailable antes de resolver DNS y escribió dos pruebas nuevas. Conservó los bloqueos de direcciones privadas, credenciales y puertos. Una comprobación externa inmutable verificó el tipo de error y la ausencia de llamadas al resolvedor.

El primer intento en línea terminó; durante la ejecución, una prueba falló y N corrigió el caso pendiente sin intervención sobre sus archivos. Una repetición en una copia nueva también terminó: tuvo una pausa de cuota y continuó conservando los recibos. Se ejecutaron las pruebas originales protegidas y las de la copia antes de aplicar la mejora con respaldo.

- Primera ejecución del equipo: 41.93 s, 6 consultas registradas a Groq. Verificación protegida adicional aprobada.
- Repetición: primer tramo 19.98 s; continuación 7.05 s. Hubo espera entre tramos; estas cifras no incluyen ese intervalo.
- Repetición, proceso conductor: pico 36.4 MiB de RSS y 0.29 s de CPU antes de su continuación. No incluye toda la computadora ni los procesos aislados de comprobación.

## Correcciones del motor hechas por Codex

- La automejora pide una sola mejora pequeña, un módulo y una prueba nueva como máximo, un puesto de trabajo y la suite completa como comprobación obligatoria. El panel permite describir el objetivo.
- `read_symbol` lee una función, clase o método con el hash del archivo completo; conserva versiones, autorización y límites de acceso. Permite trabajar sin reenviar todo el módulo.
- El estado conserva lecturas actuales de archivos propios y bloquea repetir una lectura completa sin cambios que ya esté disponible. Los cambios externos invalidan esa reutilización.
- Ollama usa respuestas con esquema JSON, un contexto actual sin repetir todos los diagnósticos y rutas de escritura limitadas al encargo. La validación de ToolAgent sigue siendo obligatoria. No se usa un formato de salida como fuente de permisos.
- Tres sustituciones que no coinciden con el texto leído detienen el intento y conservan archivos, evitando doce consultas sin avance.
- Permanecen la revisión de cambios, las pruebas originales protegidas, la comparación de versiones exactas y el respaldo antes de aplicar. No hay entrenamiento de pesos ni modificación permanente sin verificación.

## Límite del modelo local pequeño

Qwen3:1.7b, contexto 4096, dos hilos y cero GPU siguió inventando fragmentos al editar. El último intento se detuvo sin aplicar sus cambios. No se presenta como una automejora local aprobada. Las mejoras de formato y contexto reducen fallos mecánicos; no convierten un modelo pequeño en un programador fiable. Se conserva el modo **en línea gratuito**, que evita cargar ese modelo en esta computadora; no se cambia automáticamente de modo.

## Prueba adicional de puertos

Una prueba de planificación pequeña produjo una modificación y pruebas propias que aprobaban, pero una comprobación externa detectó que el puerto explícito cero seguía llegando a DNS. El verificador bloqueó ese cambio. Se intentó corregirlo, incluyendo desde el principio esa regresión como criterio del encargo, sin alterar manualmente el código generado.

Estado del intento adicional antes de la reanudación: **Esperando cuota**; verificado: **False**.

No se aplicó esa copia: los límites gratuitos o los pendientes conservados impiden darla por terminada. El fallo no se oculta como éxito.

## Validación y operación

Las 176 pruebas funcionales completas con pantalla virtual aprobaron en la versión final, sin omisiones en esa ejecución. El número y resultado quedan en `validacion_final.txt`. Los verificadores aislados omiten algunas pruebas gráficas por no disponer de pantalla en ese entorno; sus salidas indican las omisiones. Una suite aprobada no prueba que cualquier mejora futura sea correcta.

Las conexiones permanecen limitadas a modelos gratuitos permitidos, con precios cero en OpenRouter y Groq habilitado solamente por la confirmación Free sin facturación existente. No se configuraron pagos ni se compraron créditos. Las cuotas pueden pausar un trabajo; no se evita el límite creando cuentas ni cambiando a rutas de pago.

El cierre y apagado de la computadora fueron solicitados expresamente por el usuario. Los trabajos y sus recibos se guardan antes de ordenar el apagado. N no ejecuta tareas mientras la computadora está apagada.
