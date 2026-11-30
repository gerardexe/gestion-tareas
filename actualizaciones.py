# ============================================================
# AVISO DE VERSIÓN NUEVA
# ============================================================
# Una vez al día pregunta a GitHub cuál es la última versión
# publicada. La consulta es anónima: solo pide el número de
# versión, no envía tareas ni datos personales.
# ============================================================

import json
import subprocess
import sys
import urllib.request
from datetime import date

URL_ULTIMA = "https://api.github.com/repos/gerardexe/gestion-tareas/releases/latest"
CACHE = "actualizacion.json"   # recuerda la última consulta hasta el día siguiente

if sys.platform == "win32":
    COMANDO = ('powershell -NoProfile -c "irm https://raw.githubusercontent.com/'
               'gerardexe/gestion-tareas/main/install.ps1 | iex"')
else:
    COMANDO = "curl -fsSL https://raw.githubusercontent.com/gerardexe/gestion-tareas/main/install.sh | sh"


def _numero(version):
    """'v2.3.0' -> (2, 3, 0). Lanza ValueError si no tiene ese formato."""
    return tuple(int(parte) for parte in version.strip().lstrip("v").split("."))


def consultar_github():
    """Última versión publicada ('2.3.0'), o None si no hay internet o GitHub no responde."""
    try:
        pedido = urllib.request.Request(URL_ULTIMA, headers={"User-Agent": "gestion-tareas",
                                                             "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(pedido, timeout=3) as respuesta:
            return json.load(respuesta)["tag_name"].lstrip("v")
    except (OSError, ValueError, KeyError):
        return None


def version_nueva(actual, carpeta, hoy=None, consultar=consultar_github):
    """Devuelve la versión más nueva que 'actual' si existe, o None.
    Consulta GitHub como máximo una vez al día; el resto del día usa lo guardado."""
    hoy = (hoy or date.today()).isoformat()
    cache = carpeta / CACHE
    try:
        guardado = json.loads(cache.read_text(encoding="utf-8"))
        ultima = guardado["ultima"] if guardado["revisado"] == hoy else None
    except (OSError, ValueError, KeyError, TypeError):
        ultima = None
    if ultima is None:
        ultima = consultar()
        if ultima is None:
            return None   # sin internet: no se guarda nada, se reintenta la próxima vez
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"revisado": hoy, "ultima": ultima}), encoding="utf-8")
        except OSError:
            pass
    try:
        return ultima if _numero(ultima) > _numero(actual) else None
    except ValueError:
        return None


def copiar_al_portapapeles(texto):
    """Copia con la herramienta del sistema (Windows: clip, Mac: pbcopy). Devuelve True si funcionó."""
    orden = ["clip"] if sys.platform == "win32" else ["pbcopy"] if sys.platform == "darwin" else None
    if orden is None:
        return False
    try:
        return subprocess.run(orden, input=texto.encode(), timeout=5,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
