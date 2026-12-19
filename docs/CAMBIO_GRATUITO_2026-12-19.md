# Continuidad gratuita — 19 de diciembre de 2026

## Cambio de ruta

Groq prueba sus tres modelos abiertos permitidos una vez antes de ceder a OpenRouter, sin esperar hasta 90 segundos por su propia cuota. OpenRouter puede probar hasta 16 rutas de precio cero por solicitud, en lugar de cuatro. Conserva catálogo verificable, límite de precio cero y detención ante importe inesperado. El mantenimiento y el chat comparten enfriamiento y cuota diaria conocida, con cancelación, progreso y proveedores independientes. No se añaden servicios, cuentas, pagos ni inferencia local.

Si todas las cuentas gratuitas están agotadas, cambiar de nombre de modelo no elimina una cuota de cuenta. En ese caso sigue siendo necesario guardar y esperar; no se garantiza continuidad ilimitada.

## Prueba de conmutación

Pruebas controladas simulan respuestas HTTP 429 de los tres modelos de Groq y verifican el paso inmediato a un modelo gratuito de respaldo, sin alterar instrucciones ni recibos. Comprueban una ruta posterior a las primeras cuatro, la cuota diaria compartida y el agotamiento total. Un ciclo controlado completo termina una corrección con prueba fallida inicial, verificación y respaldo después del cambio de proveedor. Las respuestas de este ciclo son programadas; no se presenta como conmutación real causada por cuota real.

## Automejora real

Con las conexiones gratuitas existentes, N eligió por sí mismo un fallo en `activity.apply_event`: un evento sin `seq` lanzaba KeyError. Generó una regresión que falló antes de reparar, añadió una validación y verificó el resultado. La preparación tardó 29,346 segundos y quedó lista para aplicar; se completó después en la copia con respaldo y sin más consultas al modelo. La conexión real logró responder mediante Groq; no se afirma que ese ensayo agotara una cuota y cambiara de proveedor.

La verificación interna ejecutó 218 pruebas y omitió 26 que necesitaban pantalla. La suite final separada usa pantalla virtual para comprobar también la interfaz; su salida se adjunta en `validacion_cambio_gratuito.txt`. La corrección y su prueba inmutable se incorporan al producto, conservando las demás pruebas. No se publican claves ni datos privados de sesiones.

## Resultado final

220 pruebas aprobadas en 25,095 segundos, sin omisiones, con pantalla virtual. Instalado con respaldo `backups/cambio_gratuito_20261219_115026`; se conservó el perfil del programador de revisiones y N quedó abierto.
