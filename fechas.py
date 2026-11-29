# ============================================================
# FECHAS LÍMITE
# ============================================================
# En el archivo se guardan en formato ISO:
#   "2026-12-05T18:30"  -> con hora
#   "2026-12-05"        -> sin hora (vence al final del día)
# En pantalla se muestran como "05 dic 2026 18:30".
# ============================================================

from datetime import datetime, timedelta

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

# Niveles de aviso, del más urgente al menos urgente
VENCIDA, URGENTE, PRONTO, NORMAL, SIN_FECHA, COMPLETADA = (
    "vencida", "urgente", "pronto", "normal", "sin_fecha", "completada")


def leer(vence):
    """Texto guardado -> datetime (o None). Sin hora = vence a las 23:59 de ese día."""
    if not vence:
        return None
    momento = datetime.fromisoformat(vence)
    return momento.replace(hour=23, minute=59) if len(vence) == 10 else momento


def tiene_hora(vence):
    return bool(vence) and len(vence) > 10


def desde_formulario(fecha, hora):
    """
    "05/12/2026", "18:30" -> "2026-12-05T18:30".  Fecha vacía -> None.
    Lanza ValueError con un mensaje para el usuario si algo no es válido.
    """
    fecha, hora = fecha.strip(), hora.strip()
    if not fecha:
        if hora:
            raise ValueError("Si pones una hora, pon también la fecha.")
        return None
    try:
        dia = datetime.strptime(fecha, "%d/%m/%Y")
    except ValueError:
        raise ValueError("Fecha inválida. Usa día/mes/año, por ejemplo 05/12/2026.") from None
    if not hora:
        return dia.strftime("%Y-%m-%d")
    try:
        h = datetime.strptime(hora, "%H:%M")
    except ValueError:
        raise ValueError("Hora inválida. Usa formato de 24 horas, por ejemplo 18:30.") from None
    return dia.replace(hour=h.hour, minute=h.minute).strftime("%Y-%m-%dT%H:%M")


def a_formulario(vence):
    """"2026-12-05T18:30" -> ("05/12/2026", "18:30").  Sin fecha -> ("", "")."""
    if not vence:
        return "", ""
    momento = datetime.fromisoformat(vence)
    return momento.strftime("%d/%m/%Y"), momento.strftime("%H:%M") if tiene_hora(vence) else ""


def formatear(vence):
    """"2026-12-05T18:30" -> "05 dic 2026 18:30".  Sin fecha -> "—"."""
    if not vence:
        return "—"
    momento = datetime.fromisoformat(vence)
    texto = f"{momento.day:02d} {MESES[momento.month - 1]} {momento.year}"
    return f"{texto} {momento:%H:%M}" if tiene_hora(vence) else texto


def nivel(tarea, ahora):
    """Nivel de aviso de una tarea en el momento 'ahora'."""
    if tarea["estado"] == "Completada":
        return COMPLETADA
    momento = leer(tarea.get("vence"))
    if momento is None:
        return SIN_FECHA
    falta = momento - ahora
    if falta < timedelta(0):
        return VENCIDA
    if falta < timedelta(hours=24):
        return URGENTE
    if falta < timedelta(days=3):
        return PRONTO
    return NORMAL


# ===================== RECORDATORIOS =====================
# Cada tarea guarda la lista de recordatorios elegidos (códigos), cuáles ya se avisaron
# y, si se pospuso, hasta cuándo.
RECORDATORIOS = [  # (código, texto con hora, texto sin hora)
    ("1sem", "1 semana antes", "1 semana antes"),
    ("1dia", "1 día antes", "1 día antes"),
    ("1h", "1 hora antes", "1 hora antes"),
    ("15min", "15 min antes", "15 min antes"),
    ("hora", "A la hora", "El mismo día"),
]
SOLO_CON_HORA = {"1h", "15min"}            # no aplican a tareas sin hora
POR_DEFECTO_CON_HORA = ["1dia", "1h"]
POR_DEFECTO_SIN_HORA = ["1dia", "hora"]
HORA_AVISO_SIN_HORA = 9                    # tareas sin hora: se avisa a las 9:00

_ANTES = {"1sem": timedelta(days=7), "1dia": timedelta(days=1), "1h": timedelta(hours=1),
          "15min": timedelta(minutes=15), "hora": timedelta(0)}


def momento_recordatorio(vence, codigo):
    """Cuándo suena un recordatorio. Sin hora: a las 9:00 del día que corresponda."""
    if not tiene_hora(vence):
        if codigo in SOLO_CON_HORA:
            return None
        dia = datetime.fromisoformat(vence).replace(hour=HORA_AVISO_SIN_HORA)
        return dia - _ANTES[codigo]
    return datetime.fromisoformat(vence) - _ANTES[codigo]


def nombre_recordatorio(vence, codigo):
    for cod, con_hora, sin_hora in RECORDATORIOS:
        if cod == codigo:
            return con_hora if tiene_hora(vence) else sin_hora
    return codigo


def ya_pasados(vence, codigos, ahora):
    """Recordatorios cuyo momento ya pasó (al crear o cambiar la fecha no tiene sentido avisarlos)."""
    return [c for c in codigos if (m := momento_recordatorio(vence, c)) is not None and m <= ahora]


def recordatorios_que_tocan(tarea, ahora):
    """
    Códigos de recordatorio de la tarea que ya llegaron y no se han avisado,
    o ["pospuesto"] si se pospuso y ya pasó ese tiempo. Lista vacía si no hay nada que avisar.
    Las tareas completadas, sin fecha o ya vencidas no dan recordatorios.
    """
    if tarea["estado"] == "Completada" or not tarea.get("vence"):
        return []
    if leer(tarea["vence"]) <= ahora:
        return []
    if tarea.get("posponer") and datetime.fromisoformat(tarea["posponer"]) <= ahora:
        return ["pospuesto"]
    avisados = set(tarea.get("avisados", []))
    return [c for c in tarea.get("recordatorios", [])
            if c not in avisados and (m := momento_recordatorio(tarea["vence"], c)) is not None and m <= ahora]


def _duracion(delta):
    """timedelta -> "5 minutos", "3 horas", "2 días"."""
    minutos = max(1, int(delta.total_seconds() // 60))
    if minutos < 60:
        cantidad, unidad = minutos, "minuto"
    elif minutos < 24 * 60:
        cantidad, unidad = minutos // 60, "hora"
    else:
        cantidad, unidad = minutos // (24 * 60), "día"
    return f"{cantidad} {unidad}{'' if cantidad == 1 else 's'}"


def relativo(vence, ahora):
    """Ej: "Vence hoy a las 18:00 (en 3 horas)", "Venció ayer (hace 1 día)"."""
    momento = leer(vence)
    dias = (momento.date() - ahora.date()).days
    cuando = {-1: "ayer", 0: "hoy", 1: "mañana"}.get(dias, f"el {formatear(vence[:10])}")
    if tiene_hora(vence):
        cuando += f" a las {momento:%H:%M}"
    delta = momento - ahora
    if delta < timedelta(0):
        return f"Venció {cuando} (hace {_duracion(-delta)})"
    return f"Vence {cuando} (en {_duracion(delta)})"
