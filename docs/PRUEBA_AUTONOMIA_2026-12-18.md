# N: autonomía, internet e IA local o en línea

Fecha: 18 de diciembre de 2026. Inicio: `python3 main.py`.

## Qué quedó listo

- Guía **Cómo usar N**, disponible con F1 y sin conexión.
- Ajustes para elegir **En línea (gratuita)** o **Local (Ollama)**. Se conserva en línea como predeterminado; no cambia de modo por su cuenta ni compra créditos.
- Equipos autónomos dentro de su proyecto, archivos y comandos declarados; actividad visible por subagente, correcciones breves y conservación de recibos.
- Búsqueda y lectura de páginas públicas. Comprobadas con una página real de documentación de Python y una búsqueda real. La consulta web puede desactivarse; local la deja apagada salvo selección expresa.
- Continuación diferida cuando el servicio comunica un plazo válido. Sin solicitudes durante la espera, hasta tres continuaciones por equipo, cancelables; conserva el modo y la identidad de la carpeta. N debe estar abierto o volver a abrirse.
- Comprobaciones finales de integración sobre las versiones actuales. Una prueba fallida impide marcar el equipo como completado. Las referencias inmutables no se pueden editar con las herramientas y se montan en solo lectura al ejecutar pruebas.
- Aprendizaje de métricas y patrones seguros de trabajos verificados del mismo proyecto. No entrena pesos ni guarda instrucciones del modelo como permisos.
- Mejora de N en una copia sin claves ni datos privados. Puede preparar, trabajar y verificar automáticamente; aplicar el cambio requiere revisar la propuesta. Se comprueban pruebas originales y nuevas, versiones exactas y respaldo. Después se reinicia N.

## Validación

**164 pruebas aprobadas con pantalla virtual**, sin omisiones en esa ejecución. Incluyen interfaz, aislamiento, límites gratuitos, modo local, internet, continuidad, versiones y comprobación final.

También se verificó el mecanismo de mejora con una copia completa y un cambio de documentación de demostración: pruebas originales y de la copia aprobadas (164 cada una; 14 omitidas por no tener pantalla o componentes disponibles en ese entorno aislado). Ese cambio de demostración **no fue aplicado**.

La IA local Qwen3:1.7b ejecutó una tarea real y creó `hola.txt` en 32.64 segundos. Ollama informó aproximadamente **1.76 GiB** de modelo cargado, contexto 4096 y cero VRAM; una consulta tras la pausa confirmó que se había descargado de memoria. Es una comprobación funcional sencilla, no demuestra que pueda resolver tareas grandes. En intentos de mejorar su propia guía, ese modelo pequeño emitió argumentos inválidos y una edición que no coincidía con el archivo: se detuvo sin aplicar la mejora. La explicación de capacidad local fue añadida por Codex, no por ese intento de N.

## Prueba compleja: todavía incompleta

Objetivo: sistema de pedidos con cuatro encargos independientes, doce entregables, pruebas propias, referencia externa de negocio y comprobación final de integración. Los agentes escribieron sus entregables; Codex no corrigió esos archivos para fingir una prueba aprobada. La referencia externa permaneció intacta.

| Intento | Duración | CPU de la prueba y descendientes | Pico de RSS sumada | Resultado |
|---|---:|---:|---:|---|
| Inicial | 288.45 s | 8.566 s | 86.5 MiB | Precios y almacén completados; otros dos pausados |
| Continuación | 780.38 s | 19.787 s | 88.0 MiB | Almacén completado; tres encargos para revisar |
| Con extractos de referencia y ediciones puntuales | 327.32 s | 8.256 s | 86.2 MiB | Precios completado; otros tres pausados por disponibilidad gratuita |

Los primeros intentos también tuvieron errores de implementación y presupuestos de corrección agotados. Las mejoras no garantizan que la siguiente continuación resuelva todos los pendientes.

Las cifras de memoria incluyen la aplicación, el conductor y descendientes medidos, con posible duplicación de páginas compartidas; **no son el consumo de toda la computadora**. El modelo local y el servidor de pantalla no están incluidos. La espera remota domina el tiempo: CPU baja no implica respuesta inmediata. N recién abierto midió **50.1 MiB** de RSS.

La cuota diaria de OpenRouter quedó confirmada como agotada y Groq pidió una pausa mayor. Según el plazo recibido, la prueba queda guardada en **Esperando cuota** para **19 de diciembre de 2026, 18:00, hora de México**, manteniendo IA en línea y dos puestos. Conserva un encargo completado y tres pendientes; no hará consultas mientras espera. La comprobación `acceptance_business.TestIntegration` es obligatoria antes de dar el trabajo por terminado. Puedes cancelar la espera desde N.

No se puede afirmar que la tarea grande haya terminado sin reanudar: **no terminó**. Tampoco se puede garantizar ejecución indefinida con cuotas gratuitas. Los límites y estados pendientes son visibles y no se habilitan pagos para continuar.

