# GestorPagos

Aplicación web para controlar tarjetas de crédito, compras a cuotas y el dinero
que familiares deben cuando usan esas tarjetas.

[![CI](https://github.com/Angel17jc/GestorPagos/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Angel17jc/GestorPagos/actions/workflows/ci.yml)

![Página de inicio con próximas fechas, deudas de familiares, próximos meses y cupo](docs/capturas/inicio.png)

## Qué resuelve

Separa tres deudas que suelen mezclarse:

1. **Con el banco:** fechas de corte y pago, y cupo ocupado.
2. **De cada compra:** en qué cuota va y cuánto falta.
3. **De cada familiar:** cuánto debe y qué ha pagado.

Algunos bancos avanzan el número de cuota al facturarla, aunque nadie la haya
pagado. GestorPagos distingue entre cuota **facturada**, **pagada al banco** y
**reembolsada por el familiar**.

## Funciones

- **Inicio:** pagos vencidos, próximas fechas, quién te debe y cuánto pagarás en los próximos seis meses.
- **Tarjetas:** cupo ocupado y disponible, fechas de corte y pago calculadas, y estados de cuenta con el mínimo y el total reales.
- **Compras:** a una o varias cuotas, con o sin intereses, propias o de un familiar. También las que ya estaban en marcha.
- **Pagos y cobros:** completos o parciales. Cubren primero la cuota más antigua y se pueden anular.
- **WhatsApp:** abre el chat con el mensaje de cobro ya escrito. La aplicación no envía nada por su cuenta.

| Estado de cada cuota | Cobro por WhatsApp |
|---|---|
| ![Compra en la que el banco marca 4/12 y hay 3/12 pagadas](docs/capturas/compra.png) | ![Mensaje de cobro con el monto, la fecha y el detalle](docs/capturas/whatsapp.png) |

## Privacidad

La aplicación no guarda números de tarjeta ni códigos de seguridad. Este
repositorio solo contiene datos inventados.

Cada cuenta accede únicamente a sus propios datos, y el panel de administración
solo gestiona cuentas: no muestra tarjetas, deudas ni pagos.

El inicio de sesión limita los intentos fallidos y admite verificación en dos pasos.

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

### Cuentas y acceso

No hay registro público. La primera cuenta se crea con `createsuperuser`; las demás, con una
invitación de un solo uso desde **Cuenta → Invitaciones**. Para invitar y administrar cuentas hace
falta activar la verificación en dos pasos.

Si alguien pierde el teléfono y sus códigos de recuperación:

```bash
uv run python manage.py quitar_dos_pasos <usuario>
```

La verificación en dos pasos se cifra con `SECRET_KEY`. Al cambiarla, deja la anterior en
`SECRET_KEY_FALLBACKS`.

### Copias de seguridad

Los datos están en un volumen de Docker. Para guardar una copia en `backups/`, que git ignora:

```bash
mkdir backups
docker compose exec db pg_dump -U gestorpagos -Fc -f /tmp/copia.dump gestorpagos
docker compose cp db:/tmp/copia.dump backups/gestorpagos.dump
```

Para restaurarla, **reemplazando los datos actuales**:

```bash
docker compose cp backups/gestorpagos.dump db:/tmp/copia.dump
docker compose exec db pg_restore -U gestorpagos --clean --if-exists -d gestorpagos /tmp/copia.dump
```

## Tecnología

Python 3.13, Django 5.2 LTS y PostgreSQL 17. Las páginas se generan en el servidor, sin JavaScript.

Los saldos no se guardan: se calculan a partir de las compras y los pagos ([pagos/saldos.py](pagos/saldos.py)).
Las fechas de corte y pago están en [tarjetas/ciclos.py](tarjetas/ciclos.py).

Para ejecutar las comprobaciones:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Limitaciones

- Cada cuenta ve solo lo suyo. Los familiares no tienen acceso.
- Un pago no se puede asignar a una compra concreta.
- No contempla meses de gracia en las compras diferidas.

## Contribuir

El flujo de trabajo está en [CONTRIBUTING.md](CONTRIBUTING.md).
