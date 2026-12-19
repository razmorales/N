# Conversación y tareas durante la automejora — 19 de diciembre de 2026

N prepara sus revisiones en un trabajador separado. Conversación y equipos de subagentes conservan sus propios controles, estado y cancelación. Hay una línea independiente para la revisión y un botón para pausarla.

## Recursos y activación

- Máximo dos peticiones de modelo simultáneas entre conversación, tareas y mantenimiento; máximo una de mantenimiento. Las peticiones de primer plano que esperan tienen prioridad.
- Las comprobaciones de mantenimiento ejecutan sus procesos con `nice -n 10`. La prioridad de N y de las tareas del usuario permanece igual.
- El mantenimiento usa únicamente las conexiones gratuitas en línea ya configuradas; no carga un modelo local ni habilita facturación.
- Una mejora preparada espera cinco minutos de inactividad, sin tareas, borradores ni diálogos pendientes, antes de instalarse. Aplicación local sin más consultas al modelo, comprobación de versiones, pruebas protegidas y respaldo. El reinicio también espera reposo.
- Las hipótesis descartadas por su propia prueba se reconsideran dentro del mismo presupuesto de ocho consultas de descubrimiento. Una comprobación independiente de coherencia detecta pruebas contradictorias antes de intentar reparar; no sustituye las pruebas ejecutables.
- Se corrigió la duplicación de temporizadores de interfaz al iniciar trabajo desde el sondeo.

## Prueba real con modelos gratuitos

En el último ensayo, una conversación y una tarea de archivos de los subagentes terminaron mientras la revisión seguía activa. La tarea produjo código Python para normalizar nombres y cinco pruebas propias; también pasó criterios de aceptación externos e inmutables. Otra conversación posterior respondió con los controles disponibles.

Para garantizar solapamiento observable, el arnés retuvo temporalmente la primera respuesta real del mantenimiento hasta terminar la conversación y la tarea; no sustituyó la respuesta del modelo.

Se midieron 61,57 MiB como pico de memoria del proceso de interfaz, 0,150 segundos como mayor intervalo entre latidos de interfaz y dos peticiones de modelo simultáneas. Son medidas de ese ensayo, no de toda la computadora ni una garantía para cualquier tarea. Duración del ensayo: 19,827 segundos.

La automejora real quedó **pausada por las cuotas gratuitas**. No se instaló ninguna modificación incompleta. En un ensayo anterior se rechazó una prueba contradictoria; esto motivó la comprobación de coherencia añadida.

## Pruebas reproducibles

La suite completa, ejecutada con pantalla virtual y aislamiento de procesos disponible, terminó con **214 pruebas correctas en 23,736 segundos**. Incluye prioridad de peticiones, cancelación independiente, conversación durante revisión, procesos de baja prioridad y temporizador único.

Una prueba controlada con respuestas de modelo programadas recorre el ciclo completo de diagnóstico, prueba que falla antes de reparar, corrección, verificación, espera por borrador, respaldo, aplicación y recuperación de conversación tras reabrir la interfaz. Este ciclo controlado valida la activación; no se presenta como una automejora real terminada con la conexión cuya cuota se agotó.

## Instalación

Instalado en `/home/raziel/N` con respaldo `backups/mejora_concurrente_20261219_114309`. Se conservaron configuración, credenciales, proyectos y preferencias del programador de revisiones. N quedó abierto. No se incluyen claves, datos privados ni candidatos incompletos en GitHub.
