# Detección autónoma y ciclo completo de automejora

Fecha: 19 de diciembre de 2026.

## Cómo se usa

En **Cómo usar N → Mejorar N y ver aprendizaje**, pulsa **Detectar y completar una mejora con respaldo**. Cada pulsación autoriza un ciclo, con un solo agente y las conexiones elegidas. No inicia un bucle permanente ni hace consultas de IA al arrancar por esta función.

N recibe lecturas reales de los módulos de texto, actividad y métricas y elige qué revisar. Puede profundizar en funciones y pruebas. En la fase de detección no puede escribir ni ejecutar código. Sus archivos de permisos, conexiones, ejecutor y actualización quedan fuera del alcance automático.

Para continuar debe proponer un hallazgo concreto y una prueba unittest. La aplicación comprueba que esa prueba ejecute casos y falle en la copia original, antes de permitir la reparación. La prueba queda protegida contra escrituras y montada en solo lectura durante la ejecución del encargo. N solo puede corregir el módulo elegido; no puede cambiar los criterios para aparentar éxito.

Si aprueban la regresión, la suite del proyecto y las pruebas originales protegidas, se cotejan versiones, se aplica solo el módulo y la nueva prueba, y se guarda respaldo. Después hay que cerrar y volver a abrir N para activar el código. Si no hay un fallo demostrado, no se aplica nada. Una pausa conserva la fase y la copia; **Reanudar revisión autónoma pendiente** continúa con el mismo modo de IA.

## Prueba real sin un fallo asignado por Codex

Codex implementó el motor, los límites y la interfaz. A N no se le indicó un módulo concreto, un fallo ni una solución: el inventario incluía los tres módulos autorizados, con sus fuentes. N eligió `n_core/activity.py`, función `visible`, y propuso mejorar la tolerancia a registros incompletos.

En el caso simulado de una tarea sin `status`, la función lanzaba `KeyError`. N escribió una prueba que ejecutó ese caso y falló antes del cambio. Luego sustituyó el acceso obligatorio por una lectura con valor predeterminado. La misma prueba, sin modificar, pasó después. Las comprobaciones existentes también aprobaron. Esto demuestra tolerancia a ese registro incompleto; no establece que cualquier estructura arbitraria de tarea sea válida.

La detección, el reproducer y la corrección fueron generados por los modelos a través de N. Codex revisó el parche, añadió comprobaciones de integración de la interfaz e instaló la versión verificada. No escribió ni retocó el cambio elegido por N o su prueba. Un ensayo inicial devolvió «Sin mejora» sin modificar código; se mejoró la entrega de fuentes reales antes de ejecutar el ciclo satisfactorio.

## Validación

- La regresión generada falló primero con `KeyError: status`, y después aprobó sin cambios.
- Verificación protegida del ciclo: suite original, 169 aprobadas y 14 omitidas; suite de la copia, 170 aprobadas y 14 omitidas. Las omisiones corresponden al entorno sin pantalla y componentes gráficos de esa ejecución aislada.
- Versión final con interfaz: **186 pruebas aprobadas, sin omisiones**, incluidas las comprobaciones del ciclo, rechazo de escrituras durante la detección, falso hallazgo con prueba que ya aprobaba, preservación de claves, respaldo, recuperación tras cuota y bloqueo de cambios de modo implícitos.
- La prueba original del hallazgo se conservó idéntica durante la reparación y la aplicación.
- Se revisó visualmente el panel conservando el estilo oscuro y cian de N.

## Recursos y límites

El ciclo completo de la prueba, incluida la verificación aislada y la aplicación sobre la versión preparada, tardó **17.81 segundos**. El proceso conductor registró **37.18 MiB de RSS** máxima y **0.92 s de CPU propia**. No son cifras del consumo total de la computadora, del servicio remoto ni de todos los procesos aislados.

Se usaron solo las conexiones gratuitas existentes: GPT-OSS 120B, Qwen 3.8 27B y GPT-OSS 20B de Groq Free. No se activaron pagos, no se compraron créditos y no se cargó ni descargó un modelo local. Se mantiene un agente a la vez y hasta ocho consultas para descubrir un hallazgo; la reparación conserva sus presupuestos existentes. Las cuotas pueden pausar el ciclo.

El alcance inicial es deliberadamente pequeño: texto, actividad y métricas. Las pruebas no garantizan que toda mejora futura sea correcta. La revisión no entrena los pesos de los modelos ni concede permisos nuevos.
