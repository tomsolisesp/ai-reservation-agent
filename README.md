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
