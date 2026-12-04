# ============================================================
# MEMORIA DEL GESTOR DE TAREAS
# ============================================================
# Lee y guarda las tareas en un archivo JSON dentro de la
# carpeta personal del usuario, igual en Windows, Mac y Linux:
#   Windows:   C:\Users\<usuario>\.gestion-tareas\tareas.json
#   Mac/Linux: ~/.gestion-tareas/tareas.json
# ============================================================

import json
import os
from datetime import datetime
from pathlib import Path

ARCHIVO = Path.home() / ".gestion-tareas" / "tareas.json"

ESTADOS = ("Pendiente", "Completada")
PRIORIDADES = ("Alta", "Media", "Baja")


def _validar(tarea):
    """Lanza ValueError si una tarea leída del archivo no tiene la forma esperada."""
    if not (isinstance(tarea, dict)
            and isinstance(tarea.get("id"), int)
            and isinstance(tarea.get("nombre"), str)
            and isinstance(tarea.get("descripcion"), str)
            and tarea.get("estado") in ESTADOS
            and tarea.get("prioridad") in PRIORIDADES):
        raise ValueError(f"tarea inválida: {tarea!r}")
    # Campos opcionales: las tareas de versiones anteriores no los tienen
    vence = tarea.setdefault("vence", None)
    if vence is not None:
        datetime.fromisoformat(vence)  # lanza ValueError/TypeError si no es una fecha
    for campo in ("recordatorios", "avisados", "mimi"):   # mimi: lo que ya contó para la mascota
        lista = tarea.setdefault(campo, [])
        if not (isinstance(lista, list) and all(isinstance(c, str) for c in lista)):
            raise ValueError(f"'{campo}' inválido en tarea {tarea['id']}")
    posponer = tarea.setdefault("posponer", None)
    if posponer is not None:
        datetime.fromisoformat(posponer)


def cargar(archivo=ARCHIVO, apartar_danado=True):
    """
    Devuelve (datos, aviso).
    - datos: {"tareas": [...], "ultimo_id": int, "tema": str | None, "avisos_segundo_plano": bool,
               "mascota": dict | None}   (None: el archivo es de antes de Mimi)
    - aviso: texto para mostrar al usuario, o None si todo salió bien.
    Si el archivo está dañado NO se borra: se renombra como copia y se empieza vacío.
    Con apartar_danado=False (lo usa el vigilante) no se toca el archivo: se lanza ValueError.
    """
    vacio = {"tareas": [], "ultimo_id": 0, "tema": None, "avisos_segundo_plano": True, "mascota": None}
    if not archivo.exists():
        return vacio, None

    try:
        contenido = json.loads(archivo.read_text(encoding="utf-8"))
        tareas = contenido["tareas"]
        if not isinstance(tareas, list):
            raise ValueError("'tareas' no es una lista")
        for tarea in tareas:
            _validar(tarea)
        ultimo_id = max([contenido.get("ultimo_id", 0)] + [t["id"] for t in tareas])
        tema = contenido.get("tema")
        avisos = contenido.get("avisos_segundo_plano", True)
        mascota = contenido.get("mascota")
        return {"tareas": tareas, "ultimo_id": ultimo_id,
                "tema": tema if isinstance(tema, str) else None,
                "avisos_segundo_plano": avisos if isinstance(avisos, bool) else True,
                "mascota": mascota if isinstance(mascota, dict) else None}, None
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        if not apartar_danado:
            raise ValueError(f"archivo de tareas dañado: {error}") from error
        copia = archivo.with_name(f"tareas-danado-{datetime.now():%Y%m%d-%H%M%S}.json")
        archivo.replace(copia)
        return vacio, f"El archivo de tareas estaba dañado. Se guardó una copia en {copia} y se empezó una lista nueva."


def guardar(datos, archivo=ARCHIVO):
    """Guarda las tareas. Puede lanzar OSError (sin permisos, disco lleno...)."""
    archivo.parent.mkdir(parents=True, exist_ok=True)
    # Temporal con el número de proceso: la app y el vigilante nunca escriben el mismo temporal
    temporal = archivo.with_suffix(f".{os.getpid()}.tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    # Reemplazo atómico: si se corta la luz a mitad de camino, queda el archivo anterior entero
    os.replace(temporal, archivo)
