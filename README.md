# Claude SQL para MySQL Workbench

Plugin de MySQL Workbench que convierte instrucciones en español a SQL y las ejecuta.
Escribes `"consulta el total de ventas de 2025"`, lo seleccionas, y Claude arma la consulta
usando el esquema real de tu base.

Usa **Claude Code** con tu suscripción de Claude: no necesitas API key.

## Requisitos

- Windows con **MySQL Workbench 8.0**
- **Claude Code** instalado con npm (`npm i -g @anthropic-ai/claude-code`) y con sesión iniciada:
  corre `claude` una vez y entra con `/login`

## Instalación

1. Descarga [`claude_sql_grt.py`](claude_sql_grt.py).
2. Cópialo a la carpeta de plugins de Workbench:
   ```powershell
   Copy-Item claude_sql_grt.py "$env:APPDATA\MySQL\Workbench\modules\"
   ```
   (Otra opción: en Workbench, **Scripting → Install Plugin/Module...** y elige el archivo.)
3. Reinicia Workbench.

## Uso

1. Conéctate a tu servidor y da **doble clic** a la base en el panel SCHEMAS (debe quedar en negritas).
2. En el editor SQL escribe la instrucción y **selecciónala**:
   ```
   "dame los 10 clientes que más compraron este año"
   ```
3. Clic derecho → **Utilities → Preguntar a Claude**. También está en **Tools → Utilities**.

El plugin cambia tu texto por el SQL, deja la instrucción arriba como comentario y muestra
el resultado en la tabla de resultados normal. Mientras Claude piensa, Workbench se queda
congelado unos segundos.

### Comandos

| Comando | Qué hace |
|---------|----------|
| **Preguntar a Claude (instruccion -> SQL)** | Seleccionas una instrucción en español, la convierte en SQL y la ejecuta (solo si es de lectura). |
| **Preguntar a Claude (explicar / responder en texto)** | Seleccionas una consulta ya escrita, o escribes y seleccionas una pregunta, y Claude responde en texto. La respuesta se inserta como comentario `-- ...` justo debajo, en el editor. No ejecuta nada. |

## Seguridad

- Solo se ejecutan sentencias de lectura: `SELECT`, `WITH`, `SHOW`, `DESCRIBE`, `EXPLAIN`.
- Si Claude genera un `UPDATE`, `DELETE`, `DROP` o varias sentencias, se escriben en el editor
  **sin ejecutarse**, para que las revises tú.
- A Claude se le envían los nombres de tablas y columnas con sus tipos, y tu instrucción. **No se envían tus datos.**

## Configuración

Al inicio de `claude_sql_grt.py`:

| Variable  | Default    | Para qué |
|-----------|------------|----------|
| `MODEL`   | `"sonnet"` | `"opus"` da consultas más finas, pero es más lento |
| `TIMEOUT` | `180`      | Segundos máximos de espera a Claude |

## Problemas comunes

- **"OAuth session expired"**: en una terminal corre `claude` y dentro escribe `/logout` y luego `/login`.
- **"No encontre claude.exe"**: instala Claude Code con npm (ver Requisitos).
- **No aparece en el menú**: confirma que el archivo esté en `%APPDATA%\MySQL\Workbench\modules\` y reinicia Workbench.

## Licencia

MIT
