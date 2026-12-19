"""Guía local: no necesita modelos ni conexiones para consultarse."""
EXAMPLE='Crea un organizador de gastos en Python sin dependencias. Divide el trabajo en encargos independientes; cada encargo debe incluir sus archivos, pruebas y una guía breve. Valida importes y comprueba los resultados antes de terminar.'
GUIDE='''EMPIEZA AQUÍ

1. Elige dónde trabajar
Pulsa «Elegir proyecto…» y selecciona la carpeta de ese trabajo. Comparte solo lo que N necesite: los archivos de texto permitidos pueden enviarse a los modelos en línea. Sin proyecto puedes conversar y analizar, pero N no cambia archivos.

2. Describe un resultado concreto
Usa «Conversación» para pedir algo sencillo. Para un trabajo grande, abre «Equipo de agentes», escribe qué quieres obtener y qué condiciones debe cumplir. Indica nombres de archivos y cómo comprobar el resultado si ya los conoces.

3. Revisa e inicia el equipo
Pulsa «1. Preparar equipo». Selecciona cada fila para leer su encargo. Después pulsa «2. Iniciar equipo». «A la vez: 1» reduce la carga; 2 permite dos subagentes simultáneos. La IA en línea usa pocos recursos de esta máquina; la local usa su RAM y CPU.

4. Autoriza las acciones y sigue el avance
En el equipo, «Autónomo» aplica solo sus archivos y comprobaciones declarados. Desmárcalo para revisar cada acción; en Conversación siempre hay revisión de cambios. No amplía permisos ni instala dependencias. «Actividad» muestra qué hace el subagente; «Resultado» muestra lo que entregó. Si una revisión queda detrás de otra ventana, pulsa «Revisar acción pendiente».

5. Revisa y guarda
Al terminar, abre «Informe del equipo» y revisa los archivos y las comprobaciones. «Guardar informe .md» lo guarda en la carpeta planes de N. «Trabajos guardados» permite volver a consultar el equipo.

SI ALGO SE DETIENE
«Detener» solicita parar; los cambios aprobados se conservan. Si el servicio indica cuándo volverá a estar disponible, un equipo autónomo puede quedar en «Esperando cuota» y retomar automáticamente con el mismo proyecto y modo de IA. «Cancelar espera» lo detiene. N puede recuperar esa espera al volver a abrirlo, con un máximo de tres continuaciones diferidas. Si no hay un plazo válido o las correcciones no avanzan, conserva el trabajo para revisión. Revisa el motivo antes de «Reanudar pendientes» y elige el proyecto original. N no activa pagos para continuar. Los modelos pueden equivocarse: una comprobación aprobada no garantiza que todo esté perfecto.

CONEXIÓN Y AYUDA
En «Ajustes» elige «En línea (gratuita)» o «Local (Ollama)». En línea usa tus conexiones gratuitas. Local permite elegir entre los modelos instalados; «Ver modelos instalados» no los carga. «Capacidad local» permite elegir «Ligera» para reducir RAM o «Tareas largas» para ampliar el contexto y consumir más memoria. N no descarga modelos, no arranca Ollama ni cambia al otro modo si falla la conexión. El modo local usa dos hilos, sin GPU, y libera el modelo tras 30 segundos sin solicitudes. Para tareas grandes y computadoras modestas, conserva en línea. No pegues claves en la conversación. Groq debe seguir en Free sin facturación; si cambias de plan, desactívalo en N. En Ajustes también puedes permitir consultas de páginas públicas: no ejecutan su contenido. En modo local la consulta web está apagada salvo que la actives.

MEJORAR N
En «Mejorar N y ver aprendizaje», «Detectar y completar una mejora con respaldo» inicia un ciclo en el que N elige un fallo de texto, actividad o métricas sin que tengas que decirle cuál. Primero exige una prueba que falle antes de corregir; esa prueba queda protegida. Si aprueban la regresión y las pruebas originales, aplica solo la mejora pequeña con respaldo. Después cierra y vuelve a abrir N. Ese botón inicia un ciclo manual. Además, «Revisarme automáticamente cuando esté libre» queda activo: N espera cinco minutos sin actividad, sin tareas o borradores pendientes, y revisa como máximo una vez al día mientras esté abierto. Solo usa IA gratuita en línea para esta revisión de fondo; no cambia tu modo ni carga modelos locales. Cuando la revisión ya empezó, puedes conversar y ejecutar tareas mientras prepara y prueba la mejora en una copia. Tiene cancelación, estado y conexiones separados; las consultas comparten un máximo de dos plazas con prioridad para el usuario. Las pruebas de fondo usan baja prioridad de CPU. La instalación espera cinco minutos de reposo y a que no haya tareas, diálogos o borradores. Solo después activa el cambio mediante un reinicio que conserva tus textos y trabajo guardado. «Pausar revisión» detiene únicamente el mantenimiento. Puedes desactivar la opción en este panel. Las pausas por cuota se reintentan con una hora de espera mínima y hasta tres intentos por ciclo. Una revisión sin hallazgo demostrable no cambia la instalación. Si queda pendiente, usa «Reanudar revisión autónoma pendiente». El modo y las conexiones se conservan. «Mejorar N y ver aprendizaje» muestra métricas de tareas verificadas y permite crear una copia de su código sin claves. Escribe qué quieres mejorar: se prepara un solo encargo pequeño y un puesto de trabajo para reducir carga. Para cambios de código, la IA en línea gratuita suele ser más fiable que un modelo local muy pequeño. Trabaja en esa copia con un equipo, verifica los cambios contra las pruebas originales y las nuevas, y revisa el cambio antes de aplicar la mejora con respaldo. Después cierra y vuelve a abrir N. Esto no entrena los pesos del modelo ni le permite cambiar sus permisos.

También puedes abrir esta guía con F1, incluso mientras trabaja el equipo.

EJEMPLO PARA COPIAR
'''+EXAMPLE
