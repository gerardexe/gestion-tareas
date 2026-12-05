# ============================================================
# INSTALAR Y ACTUALIZAR (sin comandos en la terminal)
# ============================================================
# - Actualizar (tecla u, en los 3 sistemas): descarga la versión
#   nueva de la app y del vigilante, comprueba que funcionan y recién
#   ahí reemplaza los programas instalados. Si algo falla, todo queda
#   como estaba. Las tareas y Mimi no se tocan.
# - Instalar (Windows): al abrir el .exe descargado desde el
#   navegador, se instala solo (antes se usaba un comando de
#   PowerShell que Windows Defender confunde con un ataque).
# ============================================================

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import vigilante

WINDOWS = sys.platform == "win32"
EXT = ".exe" if WINDOWS else ""
APP, AVISOS = "gestion-tareas", "gestion-tareas-avisos"
URL = "https://github.com/gerardexe/gestion-tareas/releases/download/v{version}/{archivo}"
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # en Windows, sin abrir otra consola


class ErrorActualizacion(Exception):
    """Algo falló antes de reemplazar los programas: todo quedó como estaba."""


def plataforma():
    """El nombre con que se publica cada sistema: windows-x64, linux-arm64, macos-x64..."""
    arm = platform.machine().lower() in ("arm64", "aarch64")
    if WINDOWS:
        return "windows-x64"
    if sys.platform == "darwin":
        return "macos-arm64" if arm else "macos-x64"
    return "linux-arm64" if arm else "linux-x64"


def descargar(url, destino):
    """Lanza OSError si no se pudo (sin internet, archivo inexistente, disco lleno...)."""
    pedido = urllib.request.Request(url, headers={"User-Agent": "gestion-tareas"})
    with urllib.request.urlopen(pedido, timeout=60) as respuesta, open(destino, "wb") as archivo:
        shutil.copyfileobj(respuesta, archivo)
    if not WINDOWS:
        os.chmod(destino, 0o755)


def comprobar(ruta, version=None):
    """¿Funciona el programa? La app debe responder con su versión; el vigilante, con --comprobar."""
    orden = [str(ruta), "--version"] if version else [str(ruta), "--comprobar"]
    try:
        r = subprocess.run(orden, capture_output=True, text=True, timeout=120, creationflags=SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and (version is None or r.stdout.strip() == f"{APP} {version}")


def reemplazar(nuevo, actual):
    """Pone el programa nuevo en lugar del actual. En Windows un programa abierto no se puede
    sobrescribir, pero sí renombrar: el viejo queda como .viejo y se borra al abrir la próxima vez."""
    if WINDOWS and actual.exists():
        os.replace(actual, actual.with_name(f"{actual.name}.{os.getpid()}.viejo"))
    os.replace(nuevo, actual)


def limpiar_viejos(carpeta):
    """Borra los programas reemplazados en una actualización anterior (ya nadie los usa)."""
    for viejo in carpeta.glob("*.viejo"):
        try:
            viejo.unlink()
        except OSError:
            pass   # todavía abierto: se borrará la próxima vez


def reactivar_avisos(app):
    """La app nueva enciende el vigilante nuevo (si los avisos están activados en la app)."""
    r = subprocess.run([str(app), "--configurar-avisos"], capture_output=True, text=True, timeout=120,
                       creationflags=SIN_VENTANA)
    return r.stdout.strip()


def preparar(version, carpeta, origen=None):
    """Deja la app y el vigilante de 'version' junto a los instalados (gestion-tareas.nuevo.exe...)
    y comprueba que funcionan. Devuelve [(nuevo, destino)].
    origen: "este" = la app es el .exe que se está ejecutando (instalar); una carpeta = copiar
    de ahí en vez de descargar (pruebas); None = descargar todo de GitHub."""
    pares = []
    try:
        for programa in (APP, AVISOS):
            nuevo = carpeta / f"{programa}.nuevo{EXT}"   # en Windows, con .exe al final para poder ejecutarlo
            pares.append((nuevo, carpeta / f"{programa}{EXT}"))
            archivo = f"{programa}-{plataforma()}{EXT}"
            if programa == APP and origen == "este":   # instalar: la app es el .exe que se está ejecutando
                shutil.copy(sys.executable, nuevo)
            elif origen and origen != "este":
                shutil.copy(Path(origen) / archivo, nuevo)
            else:
                descargar(URL.format(version=version, archivo=archivo), nuevo)
            if not comprobar(nuevo, version if programa == APP else None):
                raise ErrorActualizacion(f"lo descargado ({archivo}) no funciona en este equipo")
        return pares
    except (OSError, ErrorActualizacion) as error:
        for nuevo, _ in pares:
            nuevo.unlink(missing_ok=True)
        if isinstance(error, ErrorActualizacion):
            raise
        raise ErrorActualizacion(f"no se pudo descargar la versión {version} ({error})") from error


def actualizar(version, carpeta=None, origen=None):
    """Instala la versión indicada encima de la actual. Devuelve el estado de los avisos.
    Lanza ErrorActualizacion (con un texto para la persona) si algo falla antes de reemplazar."""
    carpeta = carpeta or Path(sys.executable).resolve().parent
    pares = preparar(version, carpeta, origen)
    vigilante.detener()   # el vigilante viejo se cierra solo (así borra su carpeta temporal)
    try:
        for nuevo, destino in pares:
            reemplazar(nuevo, destino)
    except OSError as error:
        raise ErrorActualizacion(f"no se pudo reemplazar el programa ({error})") from error
    try:
        return reactivar_avisos(carpeta / f"{APP}{EXT}")
    except (OSError, subprocess.SubprocessError):
        return "La app se actualizó, pero no se pudo reiniciar el vigilante: presiona v en la app."


# ===================== INSTALAR EN WINDOWS =====================

def carpeta_windows():
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / APP


def debe_instalarse():
    """El .exe descargado se abrió desde fuera de su carpeta (por ejemplo, desde Descargas)."""
    return (WINDOWS and getattr(sys, "frozen", False)
            and Path(sys.executable).resolve().parent != carpeta_windows().resolve())


def _limpiar_temporales():
    """Borra las carpetas temporales (_MEI...) que dejan los programas cerrados a la fuerza.
    Solo las que nadie usa: si su python*.dll no se puede abrir para escribir, está en uso."""
    for temporal in Path(tempfile.gettempdir()).glob("_MEI*"):
        dll = next(temporal.glob("python*.dll"), None)
        if dll:
            try:
                open(dll, "r+b").close()
            except OSError:
                continue
            shutil.rmtree(temporal, ignore_errors=True)


def _agregar_al_path(carpeta):
    """Para que 'gestion-tareas' funcione en las terminales nuevas."""
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_SET_VALUE) as clave:
        try:
            actual, tipo = winreg.QueryValueEx(clave, "Path")
        except FileNotFoundError:
            actual, tipo = "", winreg.REG_EXPAND_SZ
        if str(carpeta).lower() in [p.lower() for p in actual.split(";")]:
            return
        winreg.SetValueEx(clave, "Path", 0, tipo, f"{actual};{carpeta}" if actual else str(carpeta))
    # Avisarle a Windows que cambió (WM_SETTINGCHANGE), como lo hace el panel de control
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)


def _crear_acceso(app, nombre):
    """Acceso en el menú Inicio. Las rutas van como variables de entorno: sin problemas de comillas."""
    acceso = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{nombre}.lnk"
    orden = ("$a = (New-Object -ComObject WScript.Shell).CreateShortcut($env:GT_ACCESO); "
             "$a.TargetPath = $env:GT_APP; $a.Description = $env:GT_NOMBRE; $a.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", orden], check=True,
                   capture_output=True, timeout=60, creationflags=SIN_VENTANA,
                   env={**os.environ, "GT_ACCESO": str(acceso), "GT_APP": str(app), "GT_NOMBRE": nombre})


def instalar_windows(version, interactivo=True):
    """Instala (o actualiza) desde el .exe descargado. interactivo: espera Enter y abre la app al final."""
    nombre = "Gestión de Tareas"
    carpeta = carpeta_windows()
    print(f"Instalando {nombre} {version}...")
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        limpiar_viejos(carpeta)
        avisos = actualizar(version, carpeta, os.environ.get("GESTION_TAREAS_ORIGEN") or "este")
        _limpiar_temporales()
        _agregar_al_path(carpeta)
        _crear_acceso(carpeta / f"{APP}.exe", nombre)
    except (OSError, ErrorActualizacion, subprocess.SubprocessError) as error:
        print(f"\nNo se pudo instalar: {error}")
        if interactivo:
            input("Presiona Enter para cerrar.")
        return 1
    print(avisos)
    print(f"\nListo: {nombre} {version} quedó instalada.")
    print(f"Desde ahora ábrela desde el menú Inicio (\"{nombre}\") o escribiendo gestion-tareas en una terminal nueva.")
    print("Ya puedes borrar el archivo que descargaste.")
    if interactivo:
        input("\nPresiona Enter para abrirla...")
        return subprocess.call([str(carpeta / f"{APP}.exe")])
    return 0
