# N · Coordinador de agentes gratuitos

Primera versión de N, sucesor independiente de L. Interfaz de texto en Python/Tkinter, sin sintetizador, reconocimiento de voz, Ollama ni modelos locales. No carga motores de IA en la computadora.

## Abrir

Ubuntu con Python 3.12 y Tkinter (`python3-tk`):

```bash
python3 main.py
# o
./run_n.sh
```

La aplicación no hace consultas de IA al iniciarse. En Ajustes puedes configurar una clave de OpenRouter. Si existe `~/L/config/openrouter_api_key`, puede utilizarla localmente sin copiarla ni modificar L. También admite la variable `OPENROUTER_API_KEY`.

## Trabajo con el equipo

1. Describe el objetivo en Equipo de agentes.
2. Pulsa Preparar equipo. N propone entre uno y cuatro encargos independientes.
3. Revisa los encargos y, si lo necesitas, edítalos antes de ejecutar.
4. Ejecuta con uno o dos subagentes simultáneos. Ves sus estados y resultados individuales.
5. N reúne los resultados en un informe. Puedes guardarlo en Markdown, detener el trabajo y recuperar tareas guardadas.

Esta versión de los subagentes analiza y redacta: no ejecuta comandos, abre aplicaciones, navega por sitios ni edita archivos externos. El contenido generado debe revisarse; N no afirma verificar fuentes que no ha consultado. Los informes solo se exportan al pulsar Guardar Markdown, dentro de `planes/`.

## Política de costo cero

N consulta el catálogo oficial y acepta exclusivamente identificadores `:free` o `openrouter/free` cuyo desglose de precios publicado sea numérico, conocido y exactamente cero. Una solicitud incluye límites de precio cero y no habilita plugins de búsqueda, herramientas de pago ni rutas locales. Un catálogo vencido que no se pueda actualizar bloquea el envío.

Cada operación prueba hasta cuatro rutas elegibles, aplica una pausa a las que fallan y muestra el modelo que responde. Si no consigue respuesta gratuita, se pausa; puedes reanudar después. Las cuotas compartidas del proveedor y la disponibilidad de internet siguen aplicando. Gratuito no significa necesariamente licencia de software libre ni disponibilidad ilimitada.

Al detener, las respuestas que aún estén en camino se descartan y no se lanzan más solicitudes; una conexión en curso puede tardar hasta su tiempo de espera. Los trabajos guardados permiten continuar los encargos pendientes sin repetir los completados. Los contextos de los subagentes contienen únicamente el objetivo y su encargo, no todo el historial de conversación.

## Privacidad y límites

La clave permanece local, no se guarda en informes y no se publica. Conversaciones y objetivos enviados a modelos remotos son procesados por el proveedor; no introduzcas secretos. Se eliminan patrones comunes de credenciales antes de enviar y guardar texto, sin prometer detección universal. Los trabajos se guardan en una base privada dentro de `data/`; la conversación ordinaria solo se conserva en memoria durante la sesión.

L permanece independiente. El consumo real de N depende de la interfaz, el tamaño de los textos y los trabajadores activos. No se promete un mínimo de RAM hasta medirlo.

## Pruebas

```bash
python3 -m unittest discover -s tests
```

Se comprueban los bloqueos de precios, rotación, cuotas, cancelación, aislamiento de contextos, reanudación y persistencia sin invocar modelos de pago.

[Catálogo de modelos](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties) · [Límites de precio por proveedor](https://openrouter.ai/docs/guides/routing/provider-selection)

## Estado de esta primera versión

Verificación del 16 de diciembre de 2026: **17 pruebas correctas**, incluida una prueba de interfaz en pantalla virtual. Se comprobó una respuesta remota real y un equipo real de dos subagentes con revisión final usando rutas gratuitas verificadas. La aplicación mantiene una sola instancia.

Las pruebas de rotación, agotamiento de cuota y bloqueo de precios usan respuestas simuladas: no se provocan cobros para comprobar una ruta de pago. La medición de memoria de arranque de la instalación de desarrollo no equivale a un requisito mínimo para todos los equipos.
