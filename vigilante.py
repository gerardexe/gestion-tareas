# ============================================================
# VIGILANTE DE AVISOS (avisos con la app cerrada)
# ============================================================
# Programa invisible que arranca con el computador. Cada minuto
# revisa el archivo de tareas y muestra una notificación del
# sistema cuando llega un recordatorio o se vence una tarea.
# Mientras la app está abierta se pone en pausa (avisa la app).
# ============================================================

import base64
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

import datos
import fechas

NOMBRE_APP = "Gestión de Tareas"
AUMID = "GestionTareas.Avisos"              # identificador de las notificaciones en Windows
LATIDO_APP = "app-abierta"                  # la app lo actualiza cada minuto mientras está abierta
CANDADO = "avisos.lock"                     # evita que corran dos vigilantes a la vez
REGISTRO = "avisos.log"                     # errores del vigilante (no tiene ventana donde mostrarlos)
DETENER = "detener-avisos"                  # si aparece, el vigilante se cierra solo (lo crean la app y el instalador)
MAX_INDIVIDUALES = 3                        # más avisos que esto se agrupan en una sola notificación
VENTANA_VENCIDAS = timedelta(hours=24)      # vencidas más antiguas se marcan sin notificar (evita avalanchas)
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


# ===================== NOTIFICACIONES =====================

def notificar(titulo, mensaje):
    """Muestra una notificación del sistema. Devuelve True si el sistema la aceptó."""
    try:
        if WINDOWS:
            return _notificar_windows(titulo, mensaje)
        if MAC:
            orden = ["osascript", "-e", "on run argv",
                     "-e", "display notification (item 2 of argv) with title (item 1 of argv)",
                     "-e", "end run", titulo, mensaje]
        else:
            orden = ["notify-send", f"--app-name={NOMBRE_APP}", titulo, mensaje]
        return subprocess.run(orden, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _notificar_windows(titulo, mensaje):
    xml = ('<toast><visual><binding template="ToastGeneric">'
           f'<text>{escape(titulo)}</text><text>{escape(mensaje)}</text>'
           '</binding></visual></toast>').replace("'", "''")
    script = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null;"
        "$x = New-Object Windows.Data.Xml.Dom.XmlDocument;"
        f"$x.LoadXml('{xml}');"
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{AUMID}')"
        ".Show([Windows.UI.Notifications.ToastNotification]::new($x))"
    )
    # Codificado en base64: así los acentos, comillas y emojis llegan intactos a PowerShell
    codificado = base64.b64encode(script.encode("utf-16-le")).decode()
    resultado = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado],
                               capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    return resultado.returncode == 0


def registrar_nombre_windows():
    """Hace que las notificaciones de Windows digan 'Gestión de Tareas'."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{AUMID}") as clave:
        winreg.SetValueEx(clave, "DisplayName", 0, winreg.REG_SZ, NOMBRE_APP)


# ===================== REVISIÓN (una vez por minuto) =====================

def _agregar_avisado(tarea, codigos):
    tarea["avisados"] = sorted(set(tarea["avisados"]) | set(codigos))


def _mensajes(recordatorios, vencidas, ahora):
    """Arma las notificaciones. Si son muchas, las agrupa para no llenar la pantalla."""
    mensajes = []
    if len(recordatorios) > MAX_INDIVIDUALES:
        mensajes.append((f"🔔 Tienes {len(recordatorios)} recordatorios",
                         ", ".join(t["nombre"] for t, _ in recordatorios)))
    else:
        for tarea, motivo in recordatorios:
            extra = " (pospuesto)" if motivo == "pospuesto" else ""
            mensajes.append((f"🔔 {tarea['nombre']}{extra}", fechas.relativo(tarea["vence"], ahora)))
    if len(vencidas) > MAX_INDIVIDUALES:
        mensajes.append((f"⚠️ {len(vencidas)} tareas vencidas", ", ".join(t["nombre"] for t in vencidas)))
    else:
        for tarea in vencidas:
            mensajes.append((f"⚠️ Tarea vencida: {tarea['nombre']}", fechas.relativo(tarea["vence"], ahora)))
    return mensajes


def revisar_una_vez(archivo, ahora, notificar=notificar):
    """
    Revisa las tareas y notifica lo que corresponda.
    Devuelve la lista de (título, mensaje) enviados, o None si los avisos están apagados.
    Lanza ValueError si el archivo está dañado (no lo toca: eso lo resuelve la app).
    """
    info, _ = datos.cargar(archivo, apartar_danado=False)
    if not info["avisos_segundo_plano"]:
        return None

    recordatorios, vencidas, hubo_cambios = [], [], False
    for tarea in info["tareas"]:
        codigos = fechas.recordatorios_que_tocan(tarea, ahora)
        if codigos == ["pospuesto"]:
            tarea["posponer"] = None
            recordatorios.append((tarea, "pospuesto"))
        elif codigos:
            _agregar_avisado(tarea, codigos)
            motivo = max(codigos, key=lambda c: fechas.momento_recordatorio(tarea["vence"], c))
            recordatorios.append((tarea, motivo))
        if fechas.nivel(tarea, ahora) == fechas.VENCIDA and "vencio" not in tarea["avisados"]:
            _agregar_avisado(tarea, ["vencio"])
            hubo_cambios = True
            if ahora - fechas.leer(tarea["vence"]) <= VENTANA_VENCIDAS:
                vencidas.append(tarea)

    if not (recordatorios or hubo_cambios):
        return []
    datos.guardar(info, archivo)   # primero se guarda: si la notificación falla, igual no se repite
    mensajes = _mensajes(recordatorios, vencidas, ahora)
    for titulo, mensaje in mensajes:
        notificar(titulo, mensaje)
    return mensajes


# ===================== PAUSA MIENTRAS LA APP ESTÁ ABIERTA =====================

def marcar_app_abierta(carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / LATIDO_APP).touch()


def marcar_app_cerrada(carpeta):
    (carpeta / LATIDO_APP).unlink(missing_ok=True)


def app_abierta(carpeta):
    """La app se considera abierta si actualizó su latido hace menos de 2,5 minutos
    (si la app se cerró de golpe, el vigilante retoma solo)."""
    latido = carpeta / LATIDO_APP
    return latido.exists() and time.time() - latido.stat().st_mtime < 150


# ===================== UN SOLO VIGILANTE A LA VEZ =====================

def tomar_candado(ruta):
    """Devuelve el archivo bloqueado, o None si otro proceso ya lo tiene."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    archivo = open(ruta, "a+")
    try:
        if WINDOWS:
            import msvcrt
            archivo.seek(0)
            msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return archivo
    except OSError:
        archivo.close()
        return None


def soltar_candado(archivo):
    try:
        if WINDOWS:
            import msvcrt
            archivo.seek(0)
            msvcrt.locking(archivo.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        archivo.close()


def esta_corriendo(carpeta=datos.ARCHIVO.parent):
    candado = tomar_candado(carpeta / CANDADO)
    if candado is None:
        return True
    soltar_candado(candado)
    return False


# ===================== BUCLE PRINCIPAL =====================

def registrar_error(carpeta, error):
    registro = carpeta / REGISTRO
    if registro.exists() and registro.stat().st_size > 100_000:
        registro.unlink()
    with open(registro, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {type(error).__name__}: {error}\n")


def ejecutar(archivo=datos.ARCHIVO):
    """Bucle del vigilante: revisa al inicio de cada minuto hasta que se apaguen los avisos."""
    carpeta = archivo.parent
    candado = tomar_candado(carpeta / CANDADO)
    if candado is None:
        return  # ya hay otro vigilante corriendo
    try:
        (carpeta / DETENER).unlink(missing_ok=True)  # pedido viejo, dirigido al vigilante anterior
        if WINDOWS:
            registrar_nombre_windows()
        while True:
            try:
                if not app_abierta(carpeta) and revisar_una_vez(archivo, datetime.now()) is None:
                    return  # avisos apagados desde la app
            except (ValueError, KeyError, TypeError, OSError) as error:
                registrar_error(carpeta, error)
            if _esperar_minuto(carpeta):
                return
    finally:
        soltar_candado(candado)


def _esperar_minuto(carpeta):
    """Espera al próximo minuto mirando cada segundo si le pidieron cerrarse. Devuelve True si se lo pidieron."""
    fin = time.monotonic() + 60 - datetime.now().second
    while time.monotonic() < fin:
        if (carpeta / DETENER).exists():
            (carpeta / DETENER).unlink(missing_ok=True)
            return True
        time.sleep(1)
    return False


def pedir_detener(carpeta=datos.ARCHIVO.parent, espera=5):
    """Le pide al vigilante que se cierre solo. Cerrarse solo le permite borrar su carpeta temporal,
    cosa que no alcanza a hacer si se lo fuerza. Devuelve True si ya no está corriendo."""
    if not esta_corriendo(carpeta):
        return True
    (carpeta / DETENER).touch()
    fin = time.monotonic() + espera
    while time.monotonic() < fin:
        if not esta_corriendo(carpeta):
            return True
        time.sleep(0.2)
    return False


# ===================== ARRANQUE AUTOMÁTICO =====================

NOMBRE_INICIO = "GestionTareasAvisos"
PLIST_MAC = Path.home() / "Library" / "LaunchAgents" / "com.gestiontareas.avisos.plist"
DESKTOP_LINUX = Path.home() / ".config" / "autostart" / "gestion-tareas-avisos.desktop"


def ruta_vigilante():
    """El programa del vigilante, instalado junto a la app."""
    nombre = "gestion-tareas-avisos.exe" if WINDOWS else "gestion-tareas-avisos"
    return Path(sys.executable).resolve().parent / nombre


def _activar_inicio(ruta):
    if WINDOWS:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as clave:
            winreg.SetValueEx(clave, NOMBRE_INICIO, 0, winreg.REG_SZ, f'"{ruta}"')
    elif MAC:
        PLIST_MAC.parent.mkdir(parents=True, exist_ok=True)
        # KeepAlive solo si falla: si se apaga desde la app (sale con código 0), no se reinicia
        PLIST_MAC.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.gestiontareas.avisos</string>
  <key>ProgramArguments</key><array><string>{escape(str(ruta))}</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
</dict></plist>
""", encoding="utf-8")
    else:
        DESKTOP_LINUX.parent.mkdir(parents=True, exist_ok=True)
        DESKTOP_LINUX.write_text(f"""[Desktop Entry]
Type=Application
Name={NOMBRE_APP} - avisos
Exec="{ruta}"
X-GNOME-Autostart-enabled=true
NoDisplay=true
""", encoding="utf-8")


def _quitar_inicio():
    if WINDOWS:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run",
                                0, winreg.KEY_SET_VALUE) as clave:
                winreg.DeleteValue(clave, NOMBRE_INICIO)
        except FileNotFoundError:
            pass
    elif MAC:
        PLIST_MAC.unlink(missing_ok=True)
    else:
        DESKTOP_LINUX.unlink(missing_ok=True)


def _ejecutar_orden(orden):
    subprocess.run(orden, capture_output=True, timeout=30, check=False)


def _lanzar(ruta):
    """Inicia el vigilante en segundo plano, independiente de la terminal."""
    if MAC:  # launchd lo inicia (RunAtLoad) al cargar el plist
        _ejecutar_orden(["launchctl", "bootout", f"gui/{os.getuid()}", str(PLIST_MAC)])
        _ejecutar_orden(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(PLIST_MAC)])
    elif WINDOWS:
        subprocess.Popen([str(ruta)], close_fds=True, creationflags=subprocess.DETACHED_PROCESS
                         | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    else:
        subprocess.Popen([str(ruta)], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _detener():
    if pedir_detener() and not MAC:
        return
    if WINDOWS:  # no respondió (versión vieja o colgado): a la fuerza
        _ejecutar_orden(["taskkill", "/IM", "gestion-tareas-avisos.exe", "/F"])
    elif MAC:
        _ejecutar_orden(["launchctl", "bootout", f"gui/{os.getuid()}", str(PLIST_MAC)])
    else:
        _ejecutar_orden(["pkill", "-f", "gestion-tareas-avisos"])


def configurar(activar):
    """Enciende (arranque automático + iniciar ahora) o apaga (quitar + detener) el vigilante.
    Devuelve un texto para mostrar al usuario."""
    ruta = ruta_vigilante()
    if not getattr(sys, "frozen", False) or not ruta.exists():
        return "El vigilante solo funciona en la versión instalada."
    if activar:
        _activar_inicio(ruta)
        if not esta_corriendo():
            _lanzar(ruta)
        return "Avisos con la app cerrada: activados."
    _quitar_inicio()
    _detener()
    return "Avisos con la app cerrada: desactivados."
