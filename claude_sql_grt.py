# Plugin de MySQL Workbench: selecciona una instruccion en lenguaje natural,
# Claude Code (tu suscripcion, sin API key) la convierte en SQL y se ejecuta.
import os
import re
import shutil
import subprocess

from wb import DefineModule, wbinputs
import grt
import mforms

ModuleInfo = DefineModule(name="ClaudeSQL", author="SKYACDX", version="1.0")

MODEL = "sonnet"  # cambia a "opus" si quieres consultas mas finas (mas lento)
TIMEOUT = 180

SYSTEM = (
    "Eres un generador de SQL para MySQL 8. Recibes el esquema de una base y una "
    "instruccion en espanol. Responde SOLO con una sentencia SQL valida, sin "
    "explicaciones, sin markdown, sin comentarios. Usa solo tablas y columnas del "
    "esquema dado. Solo consultas de lectura (SELECT / WITH). Si la instruccion pide "
    "modificar datos, escribe la sentencia igual pero sin ejecutarla tu."
)

SYSTEM_TEXT = (
    "Eres un experto en MySQL 8. Recibes el esquema de una base (si hay) y un texto "
    "seleccionado en el editor: puede ser una consulta SQL o una pregunta en espanol. "
    "Si es SQL, explica en espanol, paso a paso y en pocas lineas, que hace y que "
    "devuelve; menciona errores o riesgos si los ves. Si es una pregunta, respondela. "
    "Responde en texto plano: sin markdown, sin bloques de codigo, lineas de maximo "
    "100 caracteres."
)

READ_ONLY =("SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN")


def claude_exe():
    # npm puede instalar en %APPDATA%\npm o en otro prefijo (nvm, Herd...): busca el .exe
    # real junto a cada carpeta del PATH antes de caer en el shim claude.cmd
    dirs = [os.path.join(os.environ.get("APPDATA", ""), "npm")]
    dirs += os.environ.get("PATH", "").split(os.pathsep)
    for d in dirs:
        p = os.path.join(d, "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
        if d and os.path.exists(p):
            return p
    return shutil.which("claude.exe") or shutil.which("claude")


def build_prompt(schema_name, columns, instruction):
    tables = {}
    for table, col, ctype, key in columns:
        tables.setdefault(table, []).append(col + " " + ctype + (" " + key if key else ""))
    lines = ["%s(%s)" % (t, ", ".join(c)) for t, c in tables.items()]
    return "Base: %s\nEsquema:\n%s\n\nInstruccion: %s" % (schema_name, "\n".join(lines), instruction)


def clean_sql(text):
    text = re.sub(r"^```\w*\s*|\s*```$", "", text.strip())
    return text.strip().rstrip(";").strip()


def is_read_only(sql):
    # ponytail: chequeo por primera palabra; un ';' extra (aunque este en un string) bloquea la auto-ejecucion
    first = sql.split(None, 1)[0].upper() if sql else ""
    return first in READ_ONLY and ";" not in sql


def run_claude(prompt, system):
    exe = claude_exe()
    if not exe:
        raise RuntimeError("No encontre claude.exe (instala Claude Code: npm i -g @anthropic-ai/claude-code)")
    r = subprocess.run(
        [exe, "-p", "--model", MODEL, "--tools", "", "--no-session-persistence",
         "--system-prompt", system],
        input=prompt, capture_output=True, text=True, encoding="utf-8",
        timeout=TIMEOUT, cwd=os.path.expanduser("~"),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "claude termino con error")
    return r.stdout.strip()


def ask_claude(prompt):
    return clean_sql(run_claude(prompt, SYSTEM))


def as_comment(text):
    # cada linea como comentario SQL, para que el editor siga siendo ejecutable
    return "\n".join(("-- " + l).rstrip() for l in text.splitlines())


def read_columns(editor, schema):
    q = ("SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY FROM information_schema.COLUMNS "
         "WHERE TABLE_SCHEMA = '%s' ORDER BY TABLE_NAME, ORDINAL_POSITION" % schema.replace("'", "''"))
    rs = editor.executeManagementQuery(q, 0)
    cols = []
    ok = rs.goToFirstRow()
    while ok:
        cols.append(tuple(rs.stringFieldValue(i) for i in range(4)))
        ok = rs.nextRow()
    return cols


@ModuleInfo.plugin("claude.sql.ask", caption="Preguntar a Claude (instruccion -> SQL)",
                   input=[wbinputs.currentSQLEditor()], pluginMenu="SQL/Utilities")
@ModuleInfo.export(grt.INT, grt.classes.db_query_Editor)
def ask(editor):
    qe = editor.activeQueryEditor
    instruction = (qe.selectedText or "").strip().strip('"').strip()
    if not instruction:
        mforms.Utilities.show_message("Claude SQL", "Selecciona la instruccion, p. ej.:\n\"consulta el total de ventas de 2025\"", "OK", "", "")
        return 1
    schema = editor.defaultSchema
    if not schema:
        mforms.Utilities.show_message("Claude SQL", "Elige una base por defecto (doble clic sobre ella en el panel SCHEMAS).", "OK", "", "")
        return 1

    mforms.App.get().set_status_text("Claude esta armando la consulta...")
    try:
        sql = ask_claude(build_prompt(schema, read_columns(editor, schema), instruction))
    except Exception as e:
        mforms.Utilities.show_error("Claude SQL", str(e), "OK", "", "")
        return 1

    qe.replaceSelection("-- %s\n%s;" % (instruction, sql))
    if is_read_only(sql):
        editor.executeScriptAndOutputToGrid(sql)
        mforms.App.get().set_status_text("Consulta de Claude ejecutada")
    else:
        mforms.Utilities.show_warning("Claude SQL", "La sentencia modifica datos o trae varias sentencias.\nNo la ejecute: revisala y correla tu si esta bien.", "OK", "", "")
    return 0


@ModuleInfo.plugin("claude.sql.explain", caption="Preguntar a Claude (explicar / responder en texto)",
                   input=[wbinputs.currentSQLEditor()], pluginMenu="SQL/Utilities")
@ModuleInfo.export(grt.INT, grt.classes.db_query_Editor)
def explain(editor):
    qe = editor.activeQueryEditor
    selected = qe.selectedText or ""
    if not selected.strip():
        mforms.Utilities.show_message("Claude SQL", "Selecciona una consulta o escribe y selecciona una pregunta.", "OK", "", "")
        return 1
    schema = editor.defaultSchema
    mforms.App.get().set_status_text("Claude esta respondiendo...")
    try:
        cols = read_columns(editor, schema) if schema else []
        prompt = build_prompt(schema or "(ninguna)", cols, selected.strip())
        answer = run_claude(prompt, SYSTEM_TEXT)
    except Exception as e:
        mforms.Utilities.show_error("Claude SQL", str(e), "OK", "", "")
        return 1
    # deja la seleccion como estaba y pone la respuesta justo debajo, sin ejecutar nada
    qe.replaceSelection(selected.rstrip("\n") + "\n" + as_comment(answer) + "\n")
    mforms.App.get().set_status_text("Respuesta de Claude insertada")
    return 0
