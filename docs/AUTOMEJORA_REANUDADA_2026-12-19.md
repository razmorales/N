# Automejora pendiente: terminada y aplicada

Fecha: 19 de diciembre de 2026.

Se retomó el encargo guardado del puerto explícito cero, sin reemplazarlo por otra prueba. Como N se había actualizado desde la copia anterior, se creó una copia de la instalación actual y se recuperaron el objetivo, los comandos y los recibos. Se comprobó que los archivos autorizados de la instalación seguían coincidiendo con la base anterior. No había modificaciones válidas que transferir y no se restauró el resto del código viejo.

## Resultado

N escribió la corrección de `n_core/web.py` y la nueva prueba `tests/test_web_zero_port.py`. Rechaza `http://example.com:0` y `https://example.com:0` con Unavailable antes de consultar DNS. El puerto cero ya no se transforma en el puerto predeterminado. Conserva las URLs sin puerto, los puertos normales 80/443 y los bloqueos existentes.

La modificación fue generada mediante las herramientas reales de N y sus recibos de escritura, no mediante una corrección manual de Codex. Codex recuperó el entorno de prueba, revisó el resultado y gestionó la instalación y la publicación.

## Comprobaciones

- Encargo y comprobación final externa: aprobados, incluida la afirmación de que DNS no se llama con puerto cero.
- Pruebas originales protegidas: 162 aprobadas y 14 omitidas en aislamiento por el entorno gráfico o sus componentes.
- Pruebas de la copia: 163 aprobadas y 14 omitidas en aislamiento.
- Suite completa con pantalla virtual: **177 pruebas aprobadas, sin omisiones** ([salida de la ejecución](validacion_reanudacion_2026-12-19.txt)).
- Matriz independiente: **11 casos aprobados**, cubriendo puertos predeterminados y explícitos válidos, cero y ceros iniciales, puerto no permitido, credenciales y URLs mal formadas. Se usó DNS simulado, sin consultas de red reales.

El verificador de automejora comprobó las versiones exactas y aplicó solo los dos archivos generados. Se creó respaldo, se guardó el informe del equipo y N arrancó correctamente con una sola instancia. Se conservaron las conexiones y los demás trabajos.

## Modelos y recursos

Se mantuvo el modo en línea y un solo puesto de trabajo. Se usó la conexión Groq Free existente; no se activaron pagos ni se compraron créditos. No se cargó Ollama ni se descargaron modelos. Las rutas registradas fueron Qwen 3.8 27B, GPT-OSS 120B y GPT-OSS 20B. Hubo dos respuestas 429 y N usó otras rutas gratuitas permitidas.

La ejecución retomada del equipo tardó **9.45 segundos**; esta cifra excluye las verificaciones protegidas y la suite gráfica posterior. El proceso conductor alcanzó **30.4 MiB de RSS** y registró **0.377 segundos de CPU propia**. Estas cifras no representan la memoria o CPU de toda la computadora ni de todos los procesos aislados.

La prueba pendiente quedó **Completada, verificada y aplicada**. Esto no elimina los límites de cuota ni garantiza que un modelo pequeño pueda resolver cualquier automejora futura.
