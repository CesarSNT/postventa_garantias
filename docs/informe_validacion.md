# Informe de validación y pruebas (borrador generado con el proyecto)

## 1. Pruebas automáticas (Django TestCase, MySQL 8.0)
Resultado: **31 pruebas, 31 correctas** (`python manage.py test`).

| Área | Qué se comprueba |
|---|---|
| Modelo | Código único con formato `GAR-AAAA-NNNNN-XXXX`; urgencia y fecha límite según reglas; garantía vencida marcada; historial inicial siempre creado |
| Portal del propietario | Radicación con fotos; rechazo de documento incorrecto, más de 5 fotos y archivos que no son imágenes; consulta por código (sin importar mayúsculas); código desconocido; notas internas ocultas |
| Motor de clasificación | Umbrales; palabras clave (con tildes y plurales); falsos positivos evitados; reglas inactivas ignoradas; explicación guardada |
| Panel técnico | Orden por urgencia y fecha límite; el técnico solo ve sus casos y los no asignados; acceso anónimo redirigido; 403 en casos ajenos, indicadores y exportación |
| Flujo del caso | Ciclo completo recibido > asignado > en reparación > reparado > cerrado con 5 registros de historial y fechas; comentario obligatorio al reparar/rechazar; transiciones inválidas bloqueadas; reasignación; rechazo; reapertura por el propietario; calificación solo si está reparado |
| Indicadores | Total, abiertos, % dentro del plazo, calificación promedio, trazabilidad, fallas recurrentes, CSV |

## 2. Prueba de usabilidad (para completar con usuarios reales)
Pida a 3-5 personas (propietarios) y 2-3 técnicos que hagan estas tareas sin ayuda y anote tiempo y errores.

| Tarea | Éxito (sí/no) | Tiempo | Observaciones |
|---|---|---|---|
| Reportar un daño con foto y obtener el código | | | |
| Consultar el estado con el código | | | |
| Calificar una reparación | | | |
| Técnico: tomar un caso y marcarlo reparado con evidencia | | | |
| Admin: asignar un caso y leer los indicadores | | | |

Después, cada persona califica de 1 a 5: facilidad de uso, claridad de los mensajes, utilidad del seguimiento.

## 3. Tiempos de respuesta (objetivo específico 3)
Datos reales: panel `/panel/indicadores/` o `/panel/exportar.csv`. Compare con el proceso manual de la constructora
(tiempo promedio de asignación y de reparación antes del sistema) usando la misma tabla:

| Indicador | Proceso manual (antes) | Con el sistema (después) |
|---|---|---|
| Tiempo promedio hasta la primera respuesta | | |
| % de casos atendidos dentro del plazo | | |
| Tiempo promedio de reparación | | |
| % de casos con historial completo (trazabilidad) | n/a | |
| Calificación promedio del propietario | | |

Nota: los datos de `seed_demo` son de prueba y no sirven como evidencia de la investigación.
