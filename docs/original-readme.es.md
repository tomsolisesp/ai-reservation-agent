# Reserva.

Sistema pequeño de gestión de reservas construido con Django. Incluye dashboard, disponibilidad, creación/cancelación, estados de reserva y auditoría de eventos.

## Arranque local

```bash
python3 -m pip install -r requirements.txt
python3 manage.py migrate
python3 manage.py seed_demo
python3 manage.py runserver
```

Abre `http://127.0.0.1:8000/`. El usuario de demostración es `demo`; el panel administrativo queda en `/admin/`.

## Despliegue público en Render

El archivo `render.yaml` configura automáticamente un servicio Django con Python 3.13, Gunicorn y PostgreSQL. Para publicarlo:

1. Entra a [Render Blueprints](https://dashboard.render.com/blueprints/new) e inicia sesión con GitHub.
2. Selecciona `tomsolisesp/BookingReservas`.
3. Confirma el Blueprint `bookingreserva` y pulsa `Apply`.
4. Espera el build; Render mostrará una URL como `https://bookingreserva.onrender.com`.

El servicio ejecuta migraciones, carga la agenda demo solo si la base está vacía y arranca Django con Gunicorn. GitHub Pages sigue disponible como demo estática en `https://tomsolisesp.github.io/BookingReservas/`; Render es la versión real que guarda reservas.

## Qué resuelve esta versión

- `Resource`, `Availability`, `Reservation` y `ReservationEvent` como entidades principales.
- Estados `pending`, `confirmed`, `cancelled`, `completed` y `no-show`.
- La reserva es idempotente mediante `Idempotency-Key` y la base conserva los registros: cancelar cambia el estado, no borra.
- Validación de capacidad, horarios futuros y solapamientos; los estados cancelados/no-show liberan el horario.
- Índices para consultar por recurso/horario y por usuario/estado.
- Cache local para desarrollo, con configuración preparada para Redis.

## Qué falta para producción

Configurar autenticación real (OAuth2/JWT), Redis, PostgreSQL, rate limiting por usuario/IP, Celery/RQ para notificaciones y recordatorios, backups, observabilidad y pruebas de concurrencia contra PostgreSQL. Para el caso de uso real, conviene reforzar el control de solapamiento con una exclusión de rangos en PostgreSQL o slots transaccionados; SQLite sirve para desarrollo, pero no es el motor final para alta concurrencia.

## UI incluida

- Resumen con métricas y próximas reservas.
- Vista de disponibilidad por fecha y recurso.
- Formulario responsive de creación.
- Cancelación conservando la auditoría de eventos.
- Administración Django para recursos, horarios, reservas y eventos.
