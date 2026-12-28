# Flujo de trabajo

## Ramas

| Rama | Uso |
|---|---|
| `main` | Producción. Solo recibe PR desde `develop` o `hotfix/*`. |
| `develop` | Desarrollo. Recibe los PR de cada tarea. |
| `feature/<issue>-<nombre>` | Una funcionalidad. Sale de `develop`. |
| `fix/<issue>-<nombre>` | Una corrección. Sale de `develop`. |
| `hotfix/<issue>-<nombre>` | Un arreglo urgente. Sale de `main` y vuelve a `main` y `develop`. |

`main` y `develop` están protegidas: no admiten cambios directos.

## De la idea a producción

1. Crear un issue con sus criterios de aceptación.
2. Crear la rama desde `develop`.
3. Abrir un PR hacia `develop` con `Closes #<issue>`.
4. Esperar a que pase la comprobación `calidad` y fusionar con **squash**.
5. Para publicar, abrir un PR de `develop` a `main`, fusionar con **merge commit**
   y crear la etiqueta de versión (`v0.1.0`).

## Commits

Se usa [Conventional Commits](https://www.conventionalcommits.org/es/):

```text
feat: agregar registro de tarjetas
fix: corregir la fecha de pago en febrero
docs: explicar la instalación
```

## Datos de cada cuenta

Toda consulta en una vista empieza por `.de(request.user)`, o hereda de `DelUsuario`
si es una vista genérica. Lo ajeno responde 404.

`tests/test_aislamiento.py` recorre todas las direcciones con identificador. Si agregas
una con un parámetro nuevo, añádelo a `VALORES`.

## Datos

Nunca subas datos reales: ni en el código, ni en las pruebas, ni en capturas o
issues. Las claves van en `.env`, que está ignorado por git.
