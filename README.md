# N · Agente coordinador gratuito

N es un proyecto independiente de L. Funciona con modelos gratuitos en línea y una interfaz de texto ligera, sin voz, Ollama ni modelos locales.

## Abrir

En Ubuntu, Python 3.12 y Tkinter (`python3-tk`):

```bash
python3 main.py
# o
./run_n.sh
```

Para ejecutar comprobaciones de código hacen falta `bubblewrap` y `prlimit` (paquetes Ubuntu `bubblewrap` y `util-linux`). N no ejecuta código sin aislamiento si estos componentes faltan o no funcionan. No instala dependencias por su cuenta.

Configura la conexión gratuita desde Ajustes. N admite Groq Free con Qwen 3.8 27B y GPT-OSS 120B/20B y conserva OpenRouter como respaldo. Groq solo se habilita al confirmar que la cuenta está en Free sin facturación; no existe una comprobación del plan por API y debes desactivarlo antes de cambiar a un plan de pago. No se configura ningún medio de pago ni se activan planes Developer. Configura una clave de OpenRouter desde Ajustes. También puede utilizar la conexión local de `~/L/config/openrouter_api_key` sin copiarla ni modificar L, o la variable `OPENROUTER_API_KEY`. No hace consultas de IA al arrancar.

## Archivos y código: uso

1. Pulsa **Elegir proyecto** y selecciona la carpeta concreta con la que quieres trabajar. Aceptar permite leer sus archivos de texto aptos y enviarlos a modelos remotos.
2. Pide una tarea en el chat, por ejemplo: «Crea una calculadora en Python y sus pruebas». O prepara un equipo en **Equipo de agentes**, revisa sus encargos y ejecútalo.
3. Para cada escritura, N muestra el cambio completo y pide **Autorizar esta acción**. Esa autorización no concede permiso para las siguientes.
4. Para comprobar código, N muestra los argumentos del comando y los archivos incluidos en una copia temporal. Revisa y autoriza la comprobación.
5. Revisa los recibos: archivos realmente escritos, huellas de contenido, salidas de pruebas y errores. Puedes exportar el informe a Markdown.

En esta versión se pueden listar carpetas, leer texto UTF-8 de hasta 128 KB, crear y actualizar archivos de texto y ejecutar comandos de **Python 3**. No se proporcionan shell, sudo, instaladores, publicación en Git ni acceso general a aplicaciones. Las comprobaciones se ejecutan localmente en el aislamiento de N; no se habilitan herramientas de ejecución remota del proveedor. Las rutas son relativas al proyecto; no se siguen enlaces simbólicos ni duros.

Las ediciones requieren el hash de la versión leída; si el archivo cambió durante la revisión, la propuesta se rechaza. Los originales de los cambios aprobados y un registro de acciones se guardan de forma privada en `data/tool_actions/`. No hay borrado de archivos ni reversión automática. **Detener impide continuar, pero no deshace las escrituras que ya autorizaste.**

## Comprobaciones aisladas

El código se ejecuta con bubblewrap en una copia temporal de los archivos de texto permitidos del proyecto:

- Sin acceso a la carpeta personal, claves de API, micrófono, navegador ni red.
- Sin modificar los archivos del proyecto original durante una comprobación.
- Con tiempo máximo de 25 segundos, límite de salida de 64 KB y límites por proceso de memoria virtual, CPU, archivos abiertos y tamaño de archivo.
- Se recopilan los procesos al terminar, cancelar o superar los límites.

Las carpetas ocultas, `.git`, `config`, `data`, `secrets`, entornos virtuales, `node_modules`, credenciales y binarios no se copian. La copia admite hasta 500 archivos de texto y 8 MB. No es un entorno de construcción universal: proyectos con dependencias externas o compilaciones grandes pueden necesitar otra configuración en una futura versión.

## Seguir al equipo paso a paso

En **Equipo de agentes**, escribe tu objetivo, pulsa **1. Preparar equipo**, revisa los encargos y pulsa **2. Iniciar equipo**. El objetivo preparado se resume para dejar espacio al seguimiento; puedes volver a editarlo.

Cada fila muestra el subagente, su estado real, qué está haciendo y el modelo o ruta utilizado. Selecciona una fila para ver su **Actividad** reciente o su **Resultado**. El contador indica encargos terminados, agentes trabajando y autorizaciones pendientes; no estima tiempos ni inventa avances.

Las autorizaciones identifican al subagente solicitante. **Revisar acción pendiente** vuelve a mostrar la revisión abierta. El **Informe del equipo** reúne los resultados y **Guardar informe .md** los exporta. Puedes recuperar trabajos guardados; una sesión interrumpida aparece pausada, no como un agente todavía activo.

El seguimiento usa eventos de las acciones existentes: no añade consultas al modelo ni escrituras en disco por cada actualización. Se conservan como máximo 40 eventos breves por encargo, guardados con sus resultados. La actividad muestra operaciones observables, no razonamiento privado del modelo.

## Subagentes

N propone entre uno y cuatro encargos. Puedes revisarlos y editarlos antes de ejecutar; trabaja con uno o dos subagentes simultáneos. Los contextos contienen el objetivo y el encargo, no todo el historial.

Con un proyecto seleccionado, cada subagente usa las mismas herramientas y revisiones que el coordinador. Sus cambios sobre archivos compartidos se serializan y verifican por versión. Las tareas dependientes conviene ejecutarlas con un solo trabajador. Las acciones de un subagente no conceden permisos a los otros.

Para el reparto inicial, si Groq rechaza su modo JSON, N reintenta una sola vez sin ese modo auxiliar; la validación local de órdenes y las autorizaciones siguen intactas. Un rechazo de parámetros HTTP 400 no se presenta como falta de cuota. El fallo temporal de un agente no cancela a otro independiente; una cancelación del usuario o un importe inesperado sí detiene el equipo.

Si un modelo devuelve órdenes con formato incorrecto, N valida los argumentos antes de ejecutar y evita temporalmente esa ruta para intentar otra gratuita. Si tampoco obtiene órdenes válidas o se agota el presupuesto, deja el encargo para revisión. El cambio no amplía los permisos de herramientas.

En Groq, las funciones nativas de Qwen y GPT-OSS se traducen al mismo protocolo validado de N: solo listados, lecturas, escrituras revisadas, comprobaciones Python aisladas y cierre. No se activa ejecución remota del proveedor. El contenido de razonamiento no se solicita ni se guarda.

Cada agente dispone de hasta ocho turnos y ocho acciones de herramientas; los encargos con una lista estructurada de entregables admiten hasta doce turnos y doce acciones. La lista admite hasta seis archivos y dos comandos Python, y se revisa junto al encargo. Cuando existe esa lista, cada agente solo puede escribir sus entregables y ejecutar los comandos previstos para su encargo. No concede permisos: cada escritura y cada ejecución sigue necesitando su autorización concreta. Si se alcanza ese límite, hay rechazos o quedan comprobaciones fallidas, el trabajo queda para revisión. Las tareas no se marcan completadas únicamente porque el modelo diga que terminó. Si se agota la cuota después de una escritura, se conserva el recibo del cambio aplicado. El trabajo guardado permite reanudar encargos pendientes sin repetir los completados.

Los encargos preparados incluyen archivos y comandos de comprobación cuando corresponda. Antes de ejecutar pruebas, N comprueba que existan los entregables. Para aceptar el cierre, exige los archivos y las comprobaciones indicadas, con salida correcta y con las mismas versiones de archivos que se aprobaron para la ejecución. Una prueba anterior a las últimas ediciones no sirve para cerrar el trabajo. Al aprobar los criterios actuales, N cierra ese encargo con sus recibos, sin otra consulta al modelo para pedirle que diga que terminó. Puedes incluir comprobaciones de referencia aportadas por ti; los agentes no pueden modificar archivos ajenos a su lista de entregables. Los errores de comandos diferentes se conservan por separado.

Al reanudar se conservan los recibos y un resumen del intento anterior; las escrituras ya confirmadas no se olvidan ni se duplican en el historial. Editar el encargo descarta su lista anterior y los recibos de ejecución asociados: vuelve a preparar un equipo si necesitas una lista estructurada nueva.

N distingue los límites de ruta de los límites diarios de la cuenta de OpenRouter. Si la cuenta agotó el día, muestra su hora de renovación, cuando el servicio la informa, y deja de recorrer inútilmente otros modelos. Para límites breves de Groq, espera sin bucles de CPU, permite cancelar y reintenta con hasta tres tandas de tres rutas por solicitud; no espera una renovación que quede fuera de una ventana de 90 segundos desde el primer intento, y cada envío mantiene su propio tiempo de espera acotado. Si no alcanza, conserva el trabajo para reanudar.

Sin seleccionar proyecto, N sigue sirviendo para conversación, análisis y redacción; no tiene acceso a archivos externos.

## Política de costo cero

Se aceptan exclusivamente modelos `:free` o `openrouter/free` cuyo desglose de precios publicado sea numérico, conocido y exactamente cero. Cada solicitud utiliza límites de precio cero. No se habilitan plugins de pago, BYOK, compra de créditos ni respaldo local. Un catálogo vencido que no se pueda verificar bloquea los envíos.

Cada operación prueba hasta cuatro rutas gratuitas, aplica una pausa a las que fallan y muestra el modelo que responde. Si las rutas no permiten continuar, se pausa para reanudar después. Las cuotas y disponibilidad del proveedor siguen aplicando; gratuito no implica software libre ni acceso ilimitado. El código de las comprobaciones no recibe la clave ni tiene red para llamar servicios.

## Privacidad

Los archivos elegidos y las salidas de herramientas enviados a modelos remotos son procesados por sus proveedores. No incluyas secretos en el código: se bloquean ubicaciones privadas y se ocultan patrones comunes de credenciales, sin prometer detección universal. La clave se guarda localmente con permisos restringidos. `data/`, `config/`, `planes/` y `proyectos/` están excluidos de Git.

Los trabajos se conservan en una base privada; el chat ordinario solo se mantiene en memoria durante la sesión. L sigue independiente.

## Pruebas

```bash
python3 -m unittest discover -s tests
# En Ubuntu, incluidas las ventanas y ejecución aislada:
xvfb-run -a python3 -m unittest discover -s tests
```

Las pruebas de cuotas y precios son simuladas; no se provoca un cobro para comprobar una ruta de pago. Se verificó además un modelo gratuito creando archivos Python y ejecutando unittest con resultado correcto en un proyecto temporal autorizado para esa prueba.

[Catálogo oficial](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) · [Límites de precio por proveedor](https://openrouter.ai/docs/guides/routing/provider-selection)

## Optimización del 17 de diciembre de 2026

- Los agentes pueden agrupar entre una y cuatro lecturas, listados o escrituras independientes en una misma respuesta del modelo. Cada escritura sigue requiriendo revisión individual. Las comprobaciones de código van por separado; un error o rechazo impide ejecutar el resto de la tanda. Se conservan los límites de ocho turnos y ocho acciones por agente.
- Los pasos anteriores se resumen en el contexto: no se reenvía repetidamente todo el código ya escrito ni salidas antiguas extensas. Se conservan el objetivo, el intercambio más reciente y los recibos completos de las acciones; un fragmento omitido se identifica como tal.
- El enrutador solicita prioridad por latencia manteniendo el límite de precio cero. Después de una respuesta puede reutilizar directamente el modelo que respondió, solo si su identificador está en el catálogo gratuito verificado y no tiene una pausa por errores. No se añaden rutas de pago ni modelos locales.
- La interfaz comprueba eventos con menor frecuencia en reposo, reactiva rápidamente la atención al iniciar un trabajo y actualiza solo las filas que cambian. Se conserva la selección del subagente al actualizar resultados y se agrupan las lecturas repetidas del mismo trabajo.

Validación: **53 pruebas correctas**. Una comparación repetible creó los mismos dos archivos y pasó el mismo unittest aislado con **3 consultas en lugar de 4** y **16.520 caracteres de contexto enviados en lugar de 28.272** (aproximadamente 42 % menos). Conservó las tres autorizaciones: dos escrituras y una ejecución. El proveedor de esa comparación fue simulado para aislar el efecto del flujo; la ejecución de Python y los archivos fueron reales.

También se comprobó el flujo nuevo con un modelo gratuito real, creando archivos y ejecutando su prueba con salida 0. En la medición de interfaz en reposo hubo 4 comprobaciones de eventos frente a 10 durante 2,2 segundos. Es una reducción de comprobaciones, no una promesa equivalente de ahorro total de CPU o RAM. La velocidad de los proveedores y sus cuotas sigue dependiendo de servicios externos.

## Ahorro de trabajo repetido

La conexión nativa envía instrucciones breves acordes con sus funciones, el objetivo y los dos últimos intercambios completos. Resume recibos más antiguos conservando estados, huellas y errores de comprobaciones; el historial y los recibos completos siguen guardados localmente. Se reutiliza por tipo de tarea la última ruta permitida que funcionó, respetando sus pausas y el catálogo disponible.

Las versiones de archivos sin cambios reutilizan únicamente su huella, después de abrirlos sin seguir enlaces y validar identidad, tamaño y tiempos de modificación y cambio. La memoria de esas huellas está limitada a 16 entradas; las escrituras siguen haciendo su comprobación de contenido y versión completa. Los cambios, sustituciones, borrados y enlaces invalidan o rechazan la lectura almacenada.

En reposo la interfaz consulta su cola cada 2 segundos (4 si está oculta). Al enviar un encargo, vuelve a comprobar en 20 ms y mantiene el seguimiento activo. Las autorizaciones, cancelación, aislamiento y límites de agentes permanecen disponibles.

## Interfaz y tareas grandes

La interfaz conserva la paleta oscura y cian de L, con un núcleo de N dibujado sin animación continua. Solo se redibuja al cambiar de tamaño o estado y se oculta en ventanas compactas para mantener espacio para las tareas. Conversación y Equipo de agentes conservan sus controles y seguimiento individual.

Los encargos verificados cierran al aprobar sus archivos y comandos actuales, aunque haya intentos anteriores de escritura que no modificaron nada. Los errores históricos siguen visibles. Al reanudar se incluye un fragmento del último fallo real de prueba, para evitar lecturas repetidas sin diagnóstico.

Las propuestas Python de los encargos estructurados se analizan sintácticamente antes de pedir escritura. Una propuesta truncada o inválida se rechaza sin reemplazar el archivo actual. El límite de 128 KB se mantiene antes del análisis.

El agente puede indicar `expected_sha256="last_seen"` para referirse al hash congelado del último archivo que él leyó o escribió. N resuelve esa referencia desde el recibo, no desde una lectura silenciosa del archivo actual. Los cambios externos y los cambios durante la aprobación siguen rechazándose. Los hashes explícitos y `missing` para nuevas creaciones siguen admitidos.


## Menos consultas y reparaciones en la misma ejecución

Con entregables y comandos explícitos, N propone las comprobaciones pendientes cuando los archivos existen. Cada comando sigue pasando por su autorización individual, copia aislada y límites de ejecución. Se conserva el recibo y se evita repetir el mismo comando sobre las mismas versiones sin corregir nada. El último fallo ejecutado permanece en el contexto aunque se bloquee una petición repetida.

Los encargos estructurados tienen un máximo de 20 pasos/acciones propuestas y 12 consultas al modelo por ejecución. El margen permite reparar y comprobar sin que las pruebas consuman todo el presupuesto anterior de 12 pasos. No hay reanudaciones automáticas ilimitadas ni aumento de trabajadores: uno por defecto, dos como máximo. Las escrituras Python se solicitan de un archivo completo y compacto por respuesta para reducir respuestas truncadas.

Cuando todos los encargos con archivos están verificados sobre las versiones actuales, N reúne un informe local de recibos sin gastar otra consulta. Este cierre acredita esas comprobaciones, no sustituye una revisión semántica. Para encargos de análisis se conserva la revisión por modelo. Si un archivo de un encargo terminado cambia, se vuelve a comprobar; un cambio durante el cierre impide certificarlo. Las cuotas de los servicios gratuitos todavía pueden pausar una ejecución; no se activan pagos ni modelos locales.

Ante un fallo, se leen como máximo dos archivos propios citados por la salida de la prueba y se envían hasta 6000 caracteres de cada uno, con su versión observada. Son datos, no instrucciones: no amplían rutas de escritura ni autorizaciones. Las comprobaciones que ya pasaron se muestran aparte para reducir cambios innecesarios.

Las solicitudes iniciales siguen usando la ruta rápida. Solo si el checkpoint contiene una comprobación realmente fallida, Groq prioriza el GPT-OSS 120B ya permitido y usa razonamiento medio en los modelos admitidos, con salida acotada a 3600 tokens para reparar; la creación usa 2400. La cuenta y la lista de modelos gratuitos no cambian. Parámetros contrastados con [Groq](https://console.groq.com/docs/reasoning). Esto busca reducir iteraciones; no garantiza que todo modelo corrija cualquier tarea.
