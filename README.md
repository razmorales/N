# N · Agente coordinador gratuito

N coordina hasta cuatro subagentes para trabajar con archivos y código. Tiene interfaz de texto, sin voz, y permite elegir IA en línea gratuita o IA local. El modo en línea es el predeterminado y evita cargar un modelo en esta computadora.

## Abrir y aprender a usarlo

En Ubuntu, con Python 3.12 y Tkinter (`python3-tk`):

```bash
python3 main.py
# o
./run_n.sh
```

Pulsa **Cómo usar N**, junto a Ajustes, o **F1**. La guía local explica los pasos y permite copiar un ejemplo sin ejecutarlo ni sustituir tu borrador. Funciona sin conexión y puede consultarse mientras trabaja el equipo.

1. Elige la carpeta concreta del proyecto. Los archivos de texto permitidos pueden enviarse al modelo elegido; comparte solo lo necesario.
2. Usa Conversación para una petición sencilla, o describe un objetivo en Equipo de agentes y pulsa Preparar equipo.
3. Revisa los encargos y sus archivos/comprobaciones, elige uno o dos trabajadores e inicia el equipo.
4. Consulta Actividad, Resultado e Informe del equipo. Guardar informe .md lo exporta a `planes/`; Trabajos guardados recupera sus resultados.

## IA en línea o local

En **Ajustes** elige uno de los dos modos. No hay cambio automático de local a internet ni de internet a un modelo local.

- **En línea (gratuita):** Groq Free con Qwen 3.8 27B y GPT-OSS 120B/20B; OpenRouter como respaldo, limitado a modelos `:free` o `openrouter/free` con precios publicados conocidos e iguales a cero y límites de precio cero por solicitud. Un catálogo vencido no verificable bloquea envíos. Un importe inesperado detiene el equipo.
- **Local (Ollama):** solo modelos ya instalados en `127.0.0.1:11434`, excluyendo modelos cloud y catálogos con destino remoto. Ver modelos instalados consulta el catálogo sin cargarlos; automático elige el más pequeño. N no instala ni inicia Ollama ni descarga modelos. Las solicitudes usan CPU con dos hilos, una inferencia a la vez y contexto ligero de 4096 tokens, o 8192 al elegir Tareas largas (consume más RAM). La salida se limita para dejar espacio al contexto; el contenido no se trunca silenciosamente. El modelo se libera tras 30 segundos sin solicitudes. Este modo consume la RAM del modelo y puede ser más lento que la IA en línea.

Groq solo se habilita al confirmar una cuenta Free sin facturación: N no puede comprobar ese plan por API. Si cambias a un plan de pago, desactiva Groq antes de usar N. No se configura un medio de pago ni se compran créditos. Las claves se guardan en `config/` con permisos privados; también puede leerse la clave OpenRouter de L o `OPENROUTER_API_KEY`. No pegues claves en la conversación. Al arrancar N no hace consultas de IA, salvo que haya llegado la hora de continuar un equipo autónomo previamente autorizado.

Parámetros de las integraciones: [Groq](https://console.groq.com/docs/reasoning), [Ollama](https://docs.ollama.com/api).

## Autonomía con alcance definido

El equipo tiene la opción **Autónomo** activada por defecto: autoriza únicamente las escrituras de los archivos declarados y los comandos de comprobación de ese encargo, en el proyecto elegido. Las propuestas incluyen proyecto, ruta y argumentos exactos y pasan por el mismo ejecutor, auditoría, comprobación de versiones y aislamiento. No autoriza archivos de otros encargos ni comandos distintos. Desmarca la opción para revisar cada acción individualmente. En Conversación se mantiene la revisión individual de escrituras y ejecuciones.

La lista de un encargo admite hasta seis archivos y dos comandos. Para una corrección puntual, `edit_file` sustituye una coincidencia exacta y única sin reescribir el resto del archivo; conserva la misma autorización, validación Python y controles de versión que una escritura completa.

Los encargos estructurados tienen hasta 20 pasos/acciones propuestas y 12 consultas al modelo. Si un equipo autónomo agota ese presupuesto después de aplicar cambios y sigue pendiente, intenta una reparación corta adicional, limitada a ocho pasos y cuatro consultas. Si falla temporalmente el servicio después de registrar acciones, puede esperar hasta cinco minutos y hacer una única continuación corta con esos mismos límites; no se suma otra reparación después. Una cuota diaria agotada sin alternativa o un error de autorización no se trata como fallo temporal. No se repite tras un rechazo, cancelación o falta de progreso. Las cuotas y errores de servicio conservan el trabajo; no hay bucles infinitos ni rutas de pago para evitar cuotas.

N propone automáticamente los comandos pendientes cuando existen los entregables, sin gastar una consulta para ordenar cada prueba. Bloquea repetir un comando sobre las mismas versiones sin corregirlo. Se preparan extractos de las pruebas de referencia de cada rol, sin ejecutar ese código ni incluir las pruebas de otros roles. El checkpoint conserva las comprobaciones aprobadas, el último error real y lecturas acotadas de hasta dos archivos propios citados por el fallo. Solo reutiliza esas lecturas si su hash sigue vigente. La creación mantiene una ruta rápida; una comprobación fallida permite una revisión más cuidadosa dentro de los mismos modelos gratuitos.

Si el objetivo pide integración, el equipo puede declarar hasta dos `final_checks`: se ejecutan al terminar todos los encargos y también deben aprobar sobre las versiones actuales. Hasta cuatro `readonly_references`, declaradas inmutables por el objetivo, quedan protegidas contra escrituras y montadas en solo lectura durante las pruebas; un cambio externo bloquea la continuación.

Los archivos actuales y los recibos reales determinan el cierre, no la afirmación del modelo. Si cambiaron desde la comprobación, esta deja de certificar el resultado. Cuando todas las comprobaciones están vigentes, se reúne un informe local sin otra consulta. Eso acredita las pruebas indicadas, no una revisión semántica completa. Detener impide continuar pero no deshace cambios ya aplicados.

## Internet de lectura

La casilla **Permitir consultas web** está en Ajustes. En línea se habilita por defecto; al elegir Local se deshabilita salvo que la actives expresamente. El modo local no envía inferencias a servicios remotos; si habilitas web, sus consultas y URLs sí se envían a los sitios públicos elegidos.

`web_search` busca enlaces públicos y `web_read` lee páginas HTTP/HTTPS. No usan claves, cookies ni sesiones de usuario, no ejecutan JavaScript ni descargan ejecutables. Se bloquean credenciales en URLs, puertos especiales, localhost y direcciones privadas, también tras redirecciones. Se valida y fija la dirección pública de la conexión. Las páginas son datos no confiables, nunca instrucciones ni permisos nuevos. Un buscador que pida verificación produce un resultado vacío explicado, no enlaces inventados. Se puede consultar una URL pública directamente.

Esto es independiente del aislamiento del código: los programas ejecutados en pruebas siguen sin red.

## Archivos y comprobaciones

Se admiten listados, lectura UTF-8 y escritura de archivos completos de hasta 128 KB, con rutas relativas y sin seguir enlaces simbólicos ni duros. `expected_sha256="last_seen"` usa la versión realmente leída o escrita por ese agente; los cambios externos se rechazan, también durante una revisión. Los entregables Python estructurados se validan sintácticamente antes de proponerse.

El código solo se ejecuta con Python 3 sobre una copia temporal, usando `bubblewrap` y `prlimit` (`bubblewrap` y `util-linux` en Ubuntu). Sin esos componentes funcionando no se ejecuta. No hay shell, sudo, instaladores ni publicación en Git por los agentes. Las pruebas no acceden a la carpeta personal, claves, micrófono, navegador ni red, y no modifican el proyecto original. Tienen tiempo máximo de 25 segundos, salida de 64 KB y límites por proceso de CPU, memoria virtual, archivos y tamaño de salida; se recogen los descendientes al terminar o cancelar.

Se excluyen carpetas ocultas, `.git`, `config`, `data`, `backups`, credenciales, entornos, `node_modules` y binarios. La copia admite 500 archivos y 8 MB de texto. La auditoría y las versiones anteriores se guardan privadamente en `data/tool_actions/`.

## Aprendizaje y mejora de N

En la guía abre **Mejorar N y ver aprendizaje**. N conserva hasta 30 registros de trabajos verificados; usa métricas y patrones seguros del mismo proyecto como contexto en trabajos posteriores: versiones realmente leídas, correcciones pequeñas, diagnóstico antes de repetir pruebas y respeto al alcance de cada rol. Solo se conservan patrones de trabajos que terminaron con comprobaciones verificadas; no se guardan órdenes del modelo como reglas. No guarda instrucciones del modelo como permisos ni entrena sus pesos.

**Preparar mejora de N en copia** copia únicamente el código y las pruebas, sin claves ni datos privados, a `proyectos/mejora_N_*`. El trabajo anterior y cualquier borrador se guardan. Prepara un equipo con ese proyecto para proponer mejoras concretas; con Autónomo habilitado también lo inicia y, si termina, verifica automáticamente la mejora. No se modifica la instalación al preparar la copia.

**Verificar y revisar cambios** ejecuta en aislamiento tanto las pruebas originales de la instalación como las de la copia. Las originales se añaden como referencia fuera del proyecto editable de los agentes. No se puede eliminar archivos de N mediante esta función. Tras aprobar ambas comprobaciones se presenta el cambio; **Aplicar mejora verificada con respaldo** aplica solo los archivos verificados y conserva un respaldo. Si cambió la copia o la instalación, se rechaza la aplicación. Después hay que cerrar y volver a abrir N para activar el código; no se inician nuevos trabajos con una instalación pendiente de reinicio.

Las comprobaciones sin pantalla pueden omitir las pruebas gráficas. El resultado indica los límites de las pruebas; no garantiza que una mejora sea correcta en todas las situaciones.

## Recursos y pruebas del proyecto

No hay animación continua del núcleo ni consultas a IA para actualizar el seguimiento. La cola de la ventana se consulta cada dos segundos en reposo y cuatro si está oculta; al trabajar se reactiva el seguimiento. Se conservan hasta 40 eventos por encargo. El detalle muestra actividad observable, no razonamiento privado del modelo.

Para ejecutar las pruebas, con pantalla o Xvfb:

```bash
xvfb-run -a python3 -m unittest discover -s tests
```


## Retomar al recuperarse la cuota

Si un equipo autónomo de proyecto recibe una fecha de disponibilidad válida, queda en **Esperando cuota**. N no hace consultas mientras espera y usa la misma cola ligera de la ventana para comprobar la hora. Puede continuar automáticamente hasta tres veces diferidas, manteniendo el modo de IA, la carpeta original y los recibos. No programa una espera para credenciales incorrectas, importes inesperados, errores sin plazo conocido ni encargos que agotaron su reparación sin resolver sus comprobaciones.

**Cancelar espera** desactiva esa continuación y conserva los cambios. Desmarcar Autónomo, cambiar de proyecto o reemplazar el equipo también cancela la espera del equipo anterior. Si se cierra N mientras espera, al volver a abrirlo recupera un trabajo autorizado pendiente; no ejecuta nada mientras está cerrado. Si cambió el modo, la carpeta o el objetivo, no continúa por su cuenta. Puedes elegir Reanudar pendientes para continuar explícitamente con el modo nuevo. Las cuotas y límites siguen aplicándose: no se crean cuentas ni se compran créditos para evitarlos.


## Automejora pequeña y comprobada

En Cómo usar N → Mejorar N y ver aprendizaje puedes escribir un objetivo concreto. Se prepara un solo encargo, con hasta dos archivos y un puesto de trabajo. La suite completa es obligatoria; no se descartan criterios para hacerla caber. La copia, las pruebas protegidas, la revisión del cambio y el respaldo se conservan.

`read_symbol` permite leer una función, clase o método y editar con el hash del archivo completo, sin reenviar todo el módulo. El estado conserva hasta dos lecturas actuales de archivos propios y evita releer sin cambios un extracto completo que ya está disponible. Los cambios externos invalidan el contenido conservado. Tres sustituciones sin coincidencia detienen ese intento sin cambiar archivos.

El modo Ollama usa un [esquema JSON de salida](https://docs.ollama.com/capabilities/structured-outputs) y un contexto actual sin repetir todos los intercambios. Se conservan CPU con dos hilos, cero GPU, una inferencia a la vez y liberación tras la pausa. El esquema no concede permisos: las acciones siguen pasando por la validación y autorización de N. Los modelos locales muy pequeños aún pueden fallar al programar; para poco consumo de esta computadora y mejoras de código se conserva la IA gratuita en línea. No se cambia de modo automáticamente.

Véase el informe de las pruebas reales de automejora del 19 de diciembre de 2026 en `docs/AUTOMEJORA_2026-12-19.md`.


### Prueba pendiente de automejora: resuelta

N retomó el caso del puerto explícito cero, escribió la corrección y la prueba de que se rechaza antes de consultar DNS. Se verificó y aplicó con respaldo: 177 pruebas completas aprobadas, sin omisiones, y 11 casos independientes de compatibilidad. Se usaron solo las conexiones gratuitas existentes, un puesto de trabajo y ningún modelo local. [Informe de la reanudación](docs/AUTOMEJORA_REANUDADA_2026-12-19.md).


## N detecta una mejora por sí mismo

En Cómo usar N → Mejorar N y ver aprendizaje, **Detectar y completar una mejora con respaldo** inicia un solo ciclo autónomo. N recibe fuentes reales de texto, actividad y métricas, elige un hallazgo, crea una regresión que debe fallar antes de la corrección y la conserva protegida. Aplica únicamente si aprueban las pruebas originales y las nuevas, con versiones comprobadas y respaldo. Después hay que reiniciar N para activar el cambio. Si no demuestra una mejora, no aplica nada; una pausa puede retomarse desde el mismo panel.

Este modo no cambia permisos ni conexiones y no edita su ejecutor. Usa un agente y conserva la elección explícita de IA local o gratuita en línea. El botón sigue permitiendo un ciclo manual; la revisión automática durante el reposo se describe a continuación. En la prueba real eligió y corrigió la tolerancia de `activity.visible` a un registro sin estado, sin que Codex le asignara ese problema. [Informe del ciclo y sus límites](docs/REVISION_AUTONOMA_2026-12-19.md).


## Revisión automática durante el reposo

La opción **Revisarme automáticamente cuando esté libre** está activada por defecto y puede desactivarse en Mejorar N. Mientras N esté abierto, espera cinco minutos sin actividad, sin tareas activas o en espera ni borradores pendientes. Inicia un solo ciclo de baja prioridad cada 24 horas; conserva el horario entre reinicios y reutiliza la cola ligera de la ventana, sin otro sondeo de red.

Este modo automático solo funciona con la IA gratuita en línea seleccionada: no cambia el modo ni carga Ollama. Una vez iniciada, la preparación continúa en un trabajador independiente: puedes conversar y ejecutar tareas. Tiene estado y cancelación separados, y hasta dos consultas simultáneas compartidas con prioridad para las nuevas solicitudes del usuario. Las pruebas de mantenimiento se ejecutan con baja prioridad de CPU. La instalación y el reinicio esperan a que N vuelva a estar libre, sin tareas ni borradores. Las cuotas con plazo válido pueden reintentarse tras al menos una hora, con hasta tres intentos por ciclo. Un fallo no abre un bucle de consultas.

Se mantienen el hallazgo independiente, la prueba que debe fallar primero, la regresión protegida, las pruebas originales, las versiones exactas y el respaldo. Al aplicar una mejora, N se reinicia automáticamente después de guardar mensajes pendientes, objetivo, historial reciente, pestaña y trabajo guardado. El bloqueo de instancia se libera antes del reinicio. Los textos recientes se conservan en datos privados; si una carpeta cambió se solicita elegirla de nuevo. El cierre pedido por el usuario tiene prioridad. No ejecuta revisiones con N cerrado.


## Automejora concurrente

La preparación y verificación ya no usan el indicador de ocupado ni la cancelación de tus tareas. Hay una línea separada de progreso y **Pausar revisión**, que no detiene tu conversación o tu equipo. Se permiten como máximo dos consultas simultáneas en total y una de mantenimiento; las solicitudes de usuario en espera tienen prioridad. No se amplían los modelos ni se habilitan pagos.

Una mejora verificada queda **Lista para aplicar**. Se conserva en la copia y no se instala mientras escribes o ejecutas tareas. Al volver a dejar N libre cinco minutos se comprueban las versiones y se aplica con respaldo, sin nuevas consultas al modelo. El reinicio también espera reposo y conserva textos y trabajo. [Informe de concurrencia](docs/MEJORA_CONCURRENTE_2026-12-19.md).

## Continuidad entre modelos gratuitos

Si un modelo agota su cuota, N prueba otra ruta gratuita disponible conservando el encargo y sus recibos. Al agotar Groq pasa al respaldo configurado sin esperar su cuota; OpenRouter prueba hasta 16 rutas verificadas por solicitud. Chat y mantenimiento comparten las rutas temporalmente agotadas y la cuota diaria conocida, evitando repetir peticiones inútiles. Se mantienen el límite de dos consultas simultáneas y todos los controles de precio cero.

Esto no crea cuota: si todas las conexiones autorizadas se agotan, N guarda el trabajo y espera su recuperación. No abre cuentas, compra créditos ni cambia al modelo local por su cuenta. [Pruebas y automejora real](docs/CAMBIO_GRATUITO_2026-12-19.md).
