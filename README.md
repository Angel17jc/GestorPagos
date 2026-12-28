# GestorPagos

Aplicación web para controlar tarjetas de crédito, compras a cuotas y el dinero
que familiares deben cuando usan esas tarjetas.

> **Estado:** en desarrollo. Todavía no hay una versión publicada.

## Qué resuelve

Separa tres deudas que suelen mezclarse:

1. **Con el banco:** fechas de corte y pago, y cupo ocupado.
2. **De cada compra:** en qué cuota va y cuánto falta.
3. **De cada familiar:** cuánto debe y qué ha pagado.

Algunos bancos avanzan el número de cuota al facturarla, aunque nadie la haya
pagado. GestorPagos distingue entre cuota **facturada**, **pagada al banco** y
**reembolsada por el familiar**.

## Privacidad

La aplicación no guarda números de tarjeta ni códigos de seguridad. Este
repositorio solo contiene datos inventados.

## Instalación

Necesitas [uv](https://docs.astral.sh/uv/) y [Docker](https://www.docker.com/).

1. Copia `.env.example` como `.env` y rellena `SECRET_KEY` y la contraseña.
2. Ejecuta:

   ```bash
   uv sync
   docker compose up -d --wait
   uv run python manage.py migrate
   uv run python manage.py createsuperuser
   uv run python manage.py runserver 8010
   ```

3. Abre <http://127.0.0.1:8010>.

Para ejecutar las comprobaciones:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Contribuir

El flujo de trabajo está en [CONTRIBUTING.md](CONTRIBUTING.md).
