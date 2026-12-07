# ============================================================
# SISTEMA DE GESTIÓN DE TAREAS (To-Do List)
# ============================================================
# Autor:    Gerardo Huarniz Vargas
# ============================================================
# Descripción:
#   Aplicación de terminal (hecha con Textual) para gestionar
#   tareas personales: agregar, editar, completar, eliminar,
#   buscar y ver estadísticas. Cada tarea puede tener fecha y
#   hora límite, con avisos de vencimiento. Se usa con teclado
#   o mouse, tiene temas de color y guarda todo automáticamente.
#   Incluye a Mimi, una mascota que sube de nivel con tu avance.
# ============================================================

import sys
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from time import monotonic

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.screen import ModalScreen
from textual.theme import BUILTIN_THEMES, Theme
from textual.widgets import (Button, Checkbox, ContentSwitcher, DataTable, Footer, Input, Label, MaskedInput,
                             ProgressBar, Select, Static)

import datos
import fechas
import actualizaciones
import instalador
import mascota
import vigilante

VERSION = "2.6.1"

# Columna "Aviso": etiquetas rellenas, del mismo ancho y centradas
ANCHO_ETIQUETA = 12

# Tema morado de Mimi (el de por defecto)
MIMI_TEMA = Theme(
    name="mimi", dark=True,
    primary="#B794F6",     # lila: bordes, nombres de teclas
    secondary="#5FD4F4",   # celeste: encabezados, nombre de Mimi
    accent="#FF7EB6",      # rosa: selección, teclas, Mimi, XP
    warning="#FFD166",     # amarillo: por vencer, frases
    error="#FF5C7A",       # rojo-rosa: vencidas
    success="#6EE7B7",     # verde: prioridad baja, misión completada
    foreground="#EDE7FF", background="#1B1330", surface="#241A40", panel="#2D2150",
)
# Los de Textual, con los textos más legibles (los originales casi no se leían sobre su fondo)
OSCURO = replace(BUILTIN_THEMES["textual-dark"], primary="#4BA3E8", secondary="#5FD4F4", error="#E8506E")
CLARO = replace(BUILTIN_THEMES["textual-light"], secondary="#00559E", accent="#8F1D58", warning="#7A4300",
                error="#A01C3C", success="#14592D")
TEMAS = {"mimi": "Mimi", "textual-dark": "Oscuro", "textual-light": "Claro"}   # nombre interno: el que se muestra


def plural(cantidad, singular, varios):
    return f"{cantidad} {singular if cantidad == 1 else varios}"


def filas(pares, color_etiqueta):
    """Etiqueta / valor en dos columnas alineadas (la columna mide la etiqueta más larga + 2)."""
    ancho = max(len(etiqueta) for etiqueta, _, _ in pares) + 2
    partes = []
    for etiqueta, valor, estilo in pares:
        valor = valor if isinstance(valor, Text) else (str(valor), estilo)
        partes += [(etiqueta.ljust(ancho), color_etiqueta), valor, ("\n", "")]
    return Text.assemble(*partes[:-1])


def contar_avisos(tareas, ahora):
    """Cuántas tareas están vencidas y cuántas vencen en menos de 24 horas."""
    niveles = [fechas.nivel(t, ahora) for t in tareas]
    return niveles.count(fechas.VENCIDA), niveles.count(fechas.URGENTE)


# ===================== VENTANAS EMERGENTES =====================

class Bienvenida(ModalScreen):
    """Presentación al iniciar. Se cierra sola; Enter, Espacio, Esc o un clic la cierran antes."""

    SEGUNDOS = 2
    BINDINGS = [("enter", "cerrar", "Comenzar"), ("space", "cerrar", "Comenzar"), ("escape", "cerrar", "Comenzar")]

    def compose(self) -> ComposeResult:
        estrellas = "★" * 46
        with Vertical(id="bienvenida"):
            yield Label(estrellas, classes="estrellas")
            yield Label("Bienvenido al Sistema de Gestión de Tareas", classes="titulo")
            yield Label("Desarrollado por: Gerardo Huarniz Vargas")
            yield Label(f"Versión {VERSION}", classes="nota")
            yield Label(estrellas, classes="estrellas")
            yield Label("Abriendo tus tareas…", classes="pista")

    def on_mount(self) -> None:
        self.set_timer(self.SEGUNDOS, self.cerrar_sola)

    def cerrar_sola(self) -> None:
        if self.is_current:   # pudo cerrarse con una tecla justo antes
            self.dismiss(True)

    def on_click(self) -> None:
        self.dismiss()

    def action_cerrar(self) -> None:
        self.dismiss()


class FormularioTarea(ModalScreen):
    """Ventana para crear o editar una tarea. Al cerrarse devuelve un dict, o None si se cancela."""

    BINDINGS = [("escape", "cancelar", "Cancelar")]

    def __init__(self, tarea=None):
        super().__init__()
        self.tarea = tarea  # None = tarea nueva
        # Mientras no se toque ninguna casilla, los recordatorios siguen los valores por defecto
        # (cambian si la tarea tiene hora o no). Una tarea que ya tenía fecha conserva los suyos.
        self.casillas_tocadas = bool(tarea and tarea["vence"])

    def compose(self) -> ComposeResult:
        t = self.tarea or {"nombre": "", "descripcion": "", "prioridad": "Media", "vence": None,
                           "recordatorios": []}
        fecha, hora = fechas.a_formulario(t["vence"])
        marcados = t["recordatorios"] if self.casillas_tocadas else fechas.POR_DEFECTO_CON_HORA
        with Vertical(classes="dialogo"):
            yield Label("✏️  Editar tarea" if self.tarea else "➕ Nueva tarea", classes="titulo")
            yield Label("Nombre")
            yield Input(value=t["nombre"], placeholder="Ej: Estudiar para el examen", id="nombre")
            yield Label("Descripción (opcional)")
            yield Input(value=t["descripcion"], placeholder="Ej: Capítulos 3 y 4", id="descripcion")
            yield Label("Prioridad")
            yield Select([(Text.assemble(("● ", self.app.color_prioridad(p)), p), p) for p in datos.PRIORIDADES],
                         value=t["prioridad"], allow_blank=False, id="prioridad")
            yield Label("Fecha límite (opcional): día/mes/año  ·  hora de 24 h")
            with Horizontal(classes="fecha-hora"):
                yield MaskedInput(template="00/00/0000", value=fecha, placeholder="dd/mm/aaaa", id="fecha")
                yield MaskedInput(template="00:00", value=hora, placeholder="hh:mm", id="hora")
            yield Label("🔔 Recordarme")
            with Grid(classes="recordatorios"):
                for codigo, texto, _ in fechas.RECORDATORIOS:
                    yield Checkbox(texto, value=codigo in marcados, id=f"rec-{codigo}", compact=True)
            with Horizontal(classes="botones"):
                yield Button("Guardar", variant="success", id="guardar")
                yield Button("Cancelar", variant="error", id="cancelar")

    def on_mount(self) -> None:
        self.actualizar_recordatorios()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id in ("fecha", "hora"):
            self.actualizar_recordatorios()

    def on_checkbox_changed(self) -> None:
        self.casillas_tocadas = True

    def actualizar_recordatorios(self) -> None:
        """Activa/desactiva las casillas según haya fecha y hora, y cambia 'A la hora' por 'El mismo día'."""
        con_fecha = len(self.query_one("#fecha", Input).value.strip()) == 10
        con_hora = len(self.query_one("#hora", Input).value.strip()) == 5
        por_defecto = fechas.POR_DEFECTO_CON_HORA if con_hora else fechas.POR_DEFECTO_SIN_HORA
        for codigo, texto_con_hora, texto_sin_hora in fechas.RECORDATORIOS:
            casilla = self.query_one(f"#rec-{codigo}", Checkbox)
            if not self.casillas_tocadas:
                with casilla.prevent(Checkbox.Changed):  # cambio automático: no cuenta como "tocada"
                    casilla.value = codigo in por_defecto
            casilla.label = texto_con_hora if con_hora else texto_sin_hora
            casilla.disabled = not con_fecha or (codigo in fechas.SOLO_CON_HORA and not con_hora)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "guardar":
            self.guardar()
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        # Enter en "Nombre" pasa a "Descripción" y en "Fecha" pasa a "Hora"; en los demás, guarda
        siguiente = {"nombre": "#descripcion", "fecha": "#hora"}.get(event.input.id)
        if siguiente:
            self.query_one(siguiente, Input).focus()
        else:
            self.guardar()

    def guardar(self) -> None:
        nombre = self.query_one("#nombre", Input)
        if not nombre.value.strip():
            self.notify("La tarea necesita un nombre.", severity="error")
            nombre.focus()
            return
        try:
            vence = fechas.desde_formulario(self.query_one("#fecha", Input).value,
                                            self.query_one("#hora", Input).value)
        except ValueError as error:
            self.notify(str(error), severity="error")
            self.query_one("#hora" if "Hora" in str(error) else "#fecha", Input).focus()
            return
        recordatorios = [codigo for codigo, _, _ in fechas.RECORDATORIOS
                         if vence and not (casilla := self.query_one(f"#rec-{codigo}", Checkbox)).disabled
                         and casilla.value]
        self.dismiss({
            "nombre": nombre.value.strip(),
            "descripcion": self.query_one("#descripcion", Input).value.strip(),
            "prioridad": self.query_one("#prioridad", Select).value,
            "vence": vence,
            "recordatorios": recordatorios,
        })

    def action_cancelar(self) -> None:
        self.dismiss(None)


class VentanaRecordatorio(ModalScreen):
    """Aviso de un recordatorio. Al cerrarse devuelve 'visto', 'posponer' o 'completar'."""

    BINDINGS = [("escape", "visto", "Ya lo vi")]

    def __init__(self, tarea, motivo, ahora):
        super().__init__()
        self.tarea = tarea
        self.motivo = motivo   # código del recordatorio, o "pospuesto"
        self.ahora = ahora

    def compose(self) -> ComposeResult:
        t = self.tarea
        if self.motivo == "pospuesto":
            motivo = "Recordatorio pospuesto"
        else:
            motivo = f"Recordatorio: {fechas.nombre_recordatorio(t['vence'], self.motivo).lower()}"
        nivel = fechas.nivel(t, self.ahora)
        with Vertical(classes="dialogo", id="recordatorio"):
            yield Label(f"🔔 {motivo}", classes="titulo")
            yield Label(Text(t["nombre"], style="bold"))
            if t["descripcion"]:
                yield Label(Text(t["descripcion"], style="italic"))
            yield Label(Text(fechas.relativo(t["vence"], self.ahora), style=f"bold {self.app.color_aviso(nivel)}"),
                        classes="cuando")
            with Horizontal(classes="botones"):
                yield Button("Ya lo vi", variant="primary", id="visto")
                yield Button("Recordar en 10 min", id="posponer")
                yield Button("Marcar como completada", variant="success", id="completar")

    def on_mount(self) -> None:
        self.query_one("#visto", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id)

    def action_visto(self) -> None:
        self.dismiss("visto")


class VentanaActualizacion(ModalScreen):
    """Actualizar a la versión nueva con un botón: la app se descarga e instala sola."""

    BINDINGS = [("escape", "cerrar", "Cerrar")]

    def __init__(self, nueva):
        super().__init__()
        self.nueva = nueva
        self.actualizando = False

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialogo", id="actualizacion-dialogo"):
            yield Label(f"⬆️  Hay una versión nueva: {self.nueva} (tienes la {VERSION})", classes="titulo")
            yield Label("Se descarga e instala sola, sin comandos. Tus tareas y Mimi no se tocan.")
            yield Label(id="estado-actualizar", classes="nota")
            with Horizontal(classes="botones"):
                yield Button("Actualizar ahora", variant="success", id="actualizar-ahora")
                yield Button("Cerrar", variant="primary", id="cerrar")

    def on_mount(self) -> None:
        self.query_one("#actualizar-ahora", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cerrar":
            self.action_cerrar()
            return
        self.actualizando = True
        event.button.disabled = True
        self.query_one("#estado-actualizar", Label).update(
            f"Descargando la versión {self.nueva}… (puede tardar un minuto)")
        # En un hilo aparte: la app no se congela mientras descarga
        self.run_worker(self.actualizar, thread=True, exit_on_error=False)

    def actualizar(self) -> None:
        try:
            self.app.actualizar_programa(self.nueva)
        except Exception as error:   # cualquier falla se muestra: la ventana nunca queda trabada
            self.app.call_from_thread(self.terminar, False, f"No se pudo actualizar: {error}. "
                                                         "Todo quedó como estaba; puedes intentarlo de nuevo.")
        else:
            self.app.call_from_thread(self.terminar, True, f"✓ Listo. Cierra la app (tecla q) y ábrela de nuevo "
                                                        f"para usar la versión {self.nueva}.")

    def terminar(self, funciono, mensaje) -> None:
        self.actualizando = False
        self.query_one("#estado-actualizar", Label).update(mensaje)
        boton = self.query_one("#actualizar-ahora", Button)
        boton.disabled = funciono
        boton.display = not funciono
        self.query_one("#cerrar", Button).focus()
        if funciono:
            self.app.actualizacion_instalada(self.nueva)

    def action_cerrar(self) -> None:
        if not self.actualizando:   # a mitad de la descarga no se cierra: así se ve cómo termina
            self.dismiss()


class Confirmar(ModalScreen):
    """Ventana de sí/no. Al cerrarse devuelve True o False."""

    BINDINGS = [("escape", "no", "No")]

    def __init__(self, pregunta):
        super().__init__()
        self.pregunta = pregunta

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialogo"):
            yield Label(self.pregunta, classes="titulo")
            with Horizontal(classes="botones"):
                yield Button("Sí, eliminar", variant="error", id="si")
                yield Button("No", variant="primary", id="no")

    def on_mount(self) -> None:
        self.query_one("#no", Button).focus()  # la opción segura queda seleccionada

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "si")

    def action_no(self) -> None:
        self.dismiss(False)


class Estadisticas(ModalScreen):
    """Resumen de las tareas: totales, progreso y distribución por prioridad."""

    BINDINGS = [("escape", "cerrar", "Cerrar"), ("s", "cerrar", "Cerrar")]

    def __init__(self, tareas, archivo, ahora):
        super().__init__()
        self.tareas = tareas
        self.archivo = archivo
        self.ahora = ahora

    def compose(self) -> ComposeResult:
        total = len(self.tareas)
        completadas = sum(1 for t in self.tareas if t["estado"] == "Completada")
        porcentaje = completadas / total * 100 if total else 0
        vencidas, por_vencer = contar_avisos(self.tareas, self.ahora)

        color = self.app.color
        resumen = Text()
        resumen.append("Total de tareas:  ", style="bold").append(f"{total}\n")
        resumen.append("Completadas:      ", style="bold").append(f"{completadas}\n", style=color("success"))
        resumen.append("Pendientes:       ", style="bold").append(f"{total - completadas}\n", style=color("warning"))
        resumen.append("  ⚠️ Vencidas:    ", style="bold").append(f"{vencidas}\n", style=f"bold {color('error')}" if vencidas else "")
        resumen.append("  ⏰ Por vencer:  ", style="bold").append(f"{por_vencer}", style=f"bold {color('warning')}" if por_vencer else "")
        resumen.append(" (menos de 24 h)\n", style="dim")
        resumen.append("Progreso general: ", style="bold").append(f"{porcentaje:.1f}%")

        por_prioridad = Text()
        for p in datos.PRIORIDADES:
            cantidad = sum(1 for t in self.tareas if t["prioridad"] == p)
            barra = "█" * round(cantidad / total * 20) if total else ""
            estilo = self.app.color_prioridad(p)
            por_prioridad.append("● ", style=estilo).append(f"{p:<6} ")
            por_prioridad.append(f"{barra:<20}", style=estilo).append(f" {cantidad}\n")

        with Vertical(classes="dialogo"):
            yield Label("📊 Estadísticas", classes="titulo")
            yield Static(resumen)
            yield ProgressBar(total=max(total, 1), show_eta=False, id="progreso-estadisticas")
            yield Label("Distribución por prioridad", classes="subtitulo")
            yield Static(por_prioridad)
            yield Label(f"Tus tareas se guardan en:\n{self.archivo}", classes="nota")
            with Horizontal(classes="botones"):
                yield Button("Cerrar", variant="primary", id="cerrar")

    def on_mount(self) -> None:
        completadas = sum(1 for t in self.tareas if t["estado"] == "Completada")
        self.query_one(ProgressBar).update(progress=completadas)

    def on_button_pressed(self) -> None:
        self.dismiss()

    def action_cerrar(self) -> None:
        self.dismiss()


class PresentacionMimi(ModalScreen):
    """Se muestra una sola vez: tras la bienvenida (instalación nueva) o al actualizar a la versión con Mimi.
    Al cerrarse devuelve el nombre elegido."""

    PASOS = 5
    AUTO_FOCUS = None   # si no, el campo del nombre (oculto) se queda con las flechas
    BINDINGS = [
        Binding("right,enter", "siguiente", "Siguiente"),
        Binding("left", "anterior", "Anterior"),
        Binding("escape", "saltar", "Saltar"),
    ]

    def __init__(self, nombre, nivel):
        super().__init__()
        self.nombre, self.nivel = nombre, nivel
        self.paso = 0
        self.salto = 0

    def compose(self) -> ComposeResult:
        with Vertical(id="presentacion"):
            yield Label(id="p-titulo")
            yield Static(id="p-mimi")
            yield Static(id="p-texto")
            yield Static(id="p-tabla")
            yield Input(value=self.nombre, max_length=mascota.LARGO_NOMBRE, id="p-nombre")
            yield Label(id="p-puntos")
            yield Label(id="p-pista")

    def on_mount(self) -> None:
        self.mostrar()
        self.set_interval(0.5, self.animar)

    def animar(self) -> None:
        """En el primer paso Mimi da saltitos."""
        self.salto = 1 - self.salto
        if self.paso == 0:
            self.dibujar_mimi()

    def dibujar_mimi(self, animo="feliz") -> None:
        dibujo = mascota.dibujar(self.nivel, animo, recortar=True)
        if self.paso == 0:   # saltito: una línea vacía arriba o abajo
            dibujo = Text("\n") + dibujo if self.salto else dibujo + Text("\n")
        self.query_one("#p-mimi", Static).update(dibujo)

    def mostrar(self) -> None:
        p = self.paso
        titulo = self.query_one("#p-titulo", Label)
        texto = self.query_one("#p-texto", Static)
        tabla = self.query_one("#p-tabla", Static)
        nombre = self.query_one("#p-nombre", Input)
        tabla.display = p in (1, 2)
        nombre.display = p == self.PASOS - 1
        color = self.app.color
        acento, lila, amarillo = color("accent"), color("primary"), color("warning")

        if p == 0:
            titulo.update(f"¡Hola! Soy {self.nombre}")
            regalo = (f"\n\nComo ya venías usando la app, empiezo en el Nv. {self.nivel}. ¡Es mi regalo!"
                      if self.nivel > 1 else "")
            texto.update(Text.assemble(
                "Desde hoy te acompaño mientras organizas tus tareas.\n"
                "Todo lo que haces me ayuda a crecer y a cambiar.", (regalo, f"bold {amarillo}")))
            self.dibujar_mimi()
        elif p == 1:
            titulo.update("Así gano experiencia (XP)")
            texto.update("Cada vez que llego a la XP que pide mi nivel, subo uno.")
            tabla.update(filas([
                ("Agregar una tarea", f"+{mascota.XP_AGREGAR} XP  (máx. {mascota.MAX_AGREGAR_DIA} al día)", acento),
                ("Completar una tarea", f"+{mascota.XP_COMPLETAR} XP", acento),
                ("Completarla a tiempo", f"+{mascota.XP_A_TIEMPO} XP extra", acento),
                ("Abrir la app cada día", f"+{mascota.XP_RACHA} XP  (tu racha 🔥)", acento),
            ], lila))
            self.dibujar_mimi()
        elif p == 2:
            titulo.update("Cuídame")
            texto.update("Si dejas que una tarea se venza, me pongo triste.")
            tabla.update(filas([
                ("Tarea vencida", f"-{mascota.XP_VENCIDA} XP (nunca bajo de nivel)", color("error")),
                ("Racha", "si faltas un día vuelve a 0", amarillo),
                ("Pero…", "te perdono 1 día por semana", color("success")),
            ], lila))
            self.dibujar_mimi("triste")
        elif p == 3:
            titulo.update("Mi evolución")
            metas = []
            for i, apar in enumerate(mascota.GRANDES):
                if i:
                    metas.append((" → ", lila))
                alcanzada = self.nivel >= apar[0]
                metas.append((f"{'✓' if alcanzada else '?'} Nv. {apar[0]}", f"bold {acento}" if alcanzada else lila))
            texto.update(Text.assemble(
                "Cada 10 niveles cambio por completo, y cada 5 gano un accesorio.\n"
                f"¿Llegarás a ver mi forma legendaria en el Nv. {mascota.NIVEL_MAXIMO}?\n\n", *metas))
            self.dibujar_mimi()
        else:
            titulo.update("¿Cómo quieres llamarme?")
            texto.update("Escribe un nombre y presiona Enter (después lo puedes cambiar desde mi panel).")
            self.dibujar_mimi()

        self.query_one("#p-puntos", Label).update(Text.assemble(
            *[("● " if i == p else "○ ", acento if i == p else lila) for i in range(self.PASOS)]))
        # El campo del nombre solo puede tener el foco en el último paso; si no, se queda con las flechas y Enter
        nombre.can_focus = p == self.PASOS - 1
        if nombre.can_focus:
            nombre.focus()
        else:
            self.set_focus(None)
        self.query_one("#p-pista", Label).update(
            "Escribe el nombre y presiona Enter para terminar" if p == self.PASOS - 1
            else "Enter o → siguiente  ·  ← volver  ·  Esc saltar")

    def action_siguiente(self) -> None:
        if self.paso < self.PASOS - 1:
            self.paso += 1
            self.mostrar()
        else:
            self.terminar()

    def action_anterior(self) -> None:
        if self.paso > 0:
            self.paso -= 1
            self.mostrar()

    def action_saltar(self) -> None:
        self.dismiss(self.nombre)

    def on_input_submitted(self) -> None:
        self.terminar()

    def terminar(self) -> None:
        self.dismiss(self.query_one("#p-nombre", Input).value.strip() or self.nombre)


class CambiarNombre(ModalScreen):
    """Nuevo nombre para la mascota. Al cerrarse devuelve el nombre (el mismo si se cancela)."""

    BINDINGS = [("escape", "cancelar", "Cancelar")]

    def __init__(self, nombre):
        super().__init__()
        self.nombre = nombre

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialogo", id="cambiar-nombre"):
            yield Label("Nuevo nombre (Enter para guardar)", classes="titulo")
            yield Input(value=self.nombre, max_length=mascota.LARGO_NOMBRE)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or self.nombre)

    def action_cancelar(self) -> None:
        self.dismiss(self.nombre)


# ===================== APLICACIÓN PRINCIPAL =====================

class TablaTareas(DataTable):
    def on_resize(self) -> None:
        # Aquí la tabla ya tiene su tamaño nuevo; desde el on_resize de la app todavía se lee el anterior
        self.app.refrescar()   # el ancho del nombre depende del de la tabla


class GestorTareas(App):
    TITLE = "Gestión de Tareas"
    ENABLE_COMMAND_PALETTE = False  # sin el panel de Ctrl+P; los temas se cambian con la tecla t

    # El diseño se escribe con un lenguaje parecido a CSS
    CSS = """
    Screen { background: $background; }
    #cabecera { height: 1; background: $panel; padding: 0 2; }
    #cabecera Label { width: auto; }
    #titulo-app { text-style: bold; }
    #version { color: $primary; margin-left: 2; }
    #cabecera #espacio { width: 1fr; }
    #reloj { color: $primary; }

    #principal { width: 1fr; }
    #buscar { margin: 1 2 0 2; border: round $primary; background: $surface; }
    #buscar:focus { border: round $accent; }
    #tabla { margin: 1 2 0 2; height: 1fr; background: $background; scrollbar-size-horizontal: 0; }
    #tabla > .datatable--header { color: $secondary; background: $background; text-style: bold; }
    #tabla > .datatable--cursor { background: $primary 25%; color: $accent; }
    #tabla:light > .datatable--cursor { background: $primary 15%; }
    #tabla > .datatable--hover { background: $primary 10%; }

    #abajo { margin: 1 2 0 2; height: 7; border: round $primary; background: $surface; padding: 0 2; }
    #tarjeta-mimi { height: 5; align: left middle; }
    #mimi-dibujo { width: 17; height: auto; }
    #mimi-info { width: 1fr; height: auto; padding-left: 2; }
    #mimi-frase { color: $warning; }
    #mimi-nombre { color: $secondary; }
    #detalle { height: 5; content-align: left middle; }

    #barra { height: 1; margin: 1 2; }
    #barra Label { width: auto; padding-right: 1; }
    #texto-progreso { color: $primary; }
    #progreso { width: 30; }
    #progreso Bar > .bar--bar { color: $accent; }
    #progreso Bar > .bar--complete { color: $success; }
    #barra #espacio2 { width: 1fr; }
    #estado-avisos { margin: 0 2; height: 1; color: $warning; text-style: bold; display: none; }
    #actualizacion { margin: 0 2; height: 1; color: $primary; text-style: bold; display: none; }

    #panel-mimi { width: 54; display: none; border: round $primary; background: $surface;
                  padding: 0 2; margin: 1 2 1 0; }
    #panel-mimi.abierto { display: block; }
    #panel-datos, #reglas { width: 100%; }
    #panel-mimi .titulo-panel { width: 100%; text-align: center; color: $secondary; text-style: bold; margin: 1 0; }
    #panel-dibujo { width: 100%; text-align: left; content-align: center top; margin-bottom: 1; }
    #renombrar { width: auto; margin-top: 1; }
    .evolucion { height: auto; }
    .etapa { width: 1fr; height: auto; text-align: left; content-align: center top; margin-bottom: 1; }
    .etapa.bloqueada { color: $text-disabled; }

    Footer { background: $panel; }
    FooterKey { background: $panel; }
    FooterKey .footer-key--key { color: $accent; background: $panel; text-style: bold; }
    FooterKey .footer-key--description { color: $primary; }
    Toast { background: $panel; }
    Toast.-information { border-left: outer $success; }
    Toast.-information .toast--title { color: $success; }

    #actualizacion-dialogo { width: 96; }
    .fecha-hora { height: auto; }
    .fecha-hora MaskedInput { width: 1fr; }
    #fecha { margin-right: 1; }
    .recordatorios { grid-size: 3; grid-rows: 1; grid-gutter: 0 1; height: auto; margin-bottom: 1; }
    Bienvenida, FormularioTarea, Confirmar, Estadisticas, VentanaRecordatorio, VentanaActualizacion,
    CambiarNombre { align: center middle; }
    #recordatorio { width: 76; }
    #recordatorio .cuando { margin-top: 1; }
    #cambiar-nombre { width: 50; }
    #cambiar-nombre Input { border: round $primary; }
    #bienvenida { width: 54; height: auto; padding: 1 2; border: double $primary; background: $surface; }
    #bienvenida Label { width: 100%; text-align: center; }
    #bienvenida .estrellas { color: $primary; }
    #bienvenida .titulo { margin: 1 0 0 0; }
    #bienvenida .pista { margin-top: 1; color: $primary; text-style: bold; }

    PresentacionMimi { align: center middle; background: $background 70%; }
    #presentacion { width: 72; height: auto; padding: 1 3; border: double $accent; background: $surface; }
    #presentacion Label, #presentacion Static { width: 100%; }
    #p-titulo { text-align: center; color: $secondary; text-style: bold; }
    #p-mimi { height: 7; text-align: left; content-align: center middle; margin: 1 0; }
    #p-texto { text-align: center; }
    #p-tabla { margin: 1 0 0 0; padding: 0 6; }
    #p-nombre { margin: 1 8 0 8; border: round $primary; }
    #p-nombre:focus { border: round $accent; }
    #p-puntos { text-align: center; margin-top: 1; }
    #p-pista { text-align: center; color: $primary; }

    .dialogo   { width: 64; height: auto; max-height: 100%; overflow-y: auto;
                 padding: 1 2; border: thick $primary; background: $surface; }
    .titulo    { text-style: bold; margin-bottom: 1; }
    .subtitulo { text-style: bold; margin-top: 1; }
    #panel-mimi .subtitulo { width: 100%; text-align: center; color: $secondary; margin: 1 0; }
    .nota      { color: $text-muted; margin-top: 1; }
    .dialogo Input, .dialogo Select { margin-bottom: 1; }
    .botones   { height: auto; align-horizontal: right; margin-top: 1; }
    .botones Button { margin-left: 1; }
    """

    BINDINGS = [
        ("a", "agregar", "Agregar"),
        ("e", "editar", "Editar"),
        ("c", "completar", "Completar"),
        ("d", "eliminar", "Eliminar"),
        ("slash", "buscar", "Buscar"),
        ("s", "estadisticas", "Estadísticas"),
        ("t", "cambiar_tema", "Tema"),
        ("m", "panel", "Mimi"),
        ("v", "avisos", "Avisos"),
        ("u", "actualizar", "Actualizar"),   # solo aparece si hay una versión nueva
        Binding("escape", "volver_tabla", "Volver", show=False),
        ("q", "quit", "Salir"),
    ]

    def __init__(self, archivo=datos.ARCHIVO):
        super().__init__()
        self.archivo = archivo
        self.primera_vez = not archivo.exists()
        # Antes de leer las tareas: avisar al vigilante que la app está abierta (se pone en pausa)
        vigilante.marcar_app_abierta(archivo.parent)
        info, self.aviso = datos.cargar(archivo)
        self.tareas = info["tareas"]
        self.ultimo_id = info["ultimo_id"]
        self.tema_guardado = info["tema"]
        self.avisos_segundo_plano = info["avisos_segundo_plano"]
        # Mimi: si el archivo es de una versión anterior, empieza en el Nv. 2 (regalo por venir de antes)
        self.mimi_llega = info["mascota"] is None
        self.mimi = (mascota.nueva(1 if self.primera_vez else 2) if self.mimi_llega
                     else mascota.normalizar(info["mascota"]))
        self.ahora = datetime.now   # las pruebas lo reemplazan para simular otra hora
        self.vencidas_ids = set()   # para detectar las tareas que se vencen con la app abierta
        self.cola_recordatorios = []        # (tarea, motivo) esperando su ventana
        self.mostrando_recordatorio = False
        # Aviso de versión nueva: solo en la versión instalada (desde el código o en las pruebas, no consulta)
        self.buscar_version = actualizaciones.version_nueva if getattr(sys, "frozen", False) else None
        self.actualizar_programa = instalador.actualizar   # las pruebas lo reemplazan (no descargan nada)
        self.version_disponible = None
        self.inicio_terminado = False   # bienvenida (y presentación de Mimi) cerradas
        self.ignorar_enter_hasta = 0    # justo después de que la bienvenida se cierra sola
        self.fila_marcada = None        # fila con la barrita de color a la izquierda
        self.volver_a_mimi = None       # temporizador: del detalle de la tarea de vuelta a Mimi
        self.paso = 0                   # animación (parpadeo, legendario)

    def compose(self) -> ComposeResult:
        with Horizontal(id="cabecera"):
            yield Label("Gestión de Tareas", id="titulo-app")
            yield Label(f"v{VERSION}", id="version")
            yield Label(id="espacio")
            yield Label(id="reloj")
        with Horizontal():
            with Vertical(id="principal"):
                yield Input(placeholder="Buscar tarea…  (tecla /)", id="buscar")
                # cursor_foreground_priority="renderable": en la fila seleccionada, los textos con color propio
                # (etiquetas de aviso, fechas, prioridades) conservan su color en vez de tomar el del tema
                yield TablaTareas(id="tabla", cursor_type="row", cursor_foreground_priority="renderable")
                # Abajo se turnan Mimi y el detalle de la tarea seleccionada
                with ContentSwitcher(id="abajo", initial="tarjeta-mimi"):
                    with Horizontal(id="tarjeta-mimi"):
                        yield Static(id="mimi-dibujo")
                        with Vertical(id="mimi-info"):
                            yield Label(id="mimi-frase")
                            yield Label(id="mimi-nombre")
                            yield Label(id="mimi-xp")
                    yield Static(id="detalle")
                with Horizontal(id="barra"):
                    yield Label(id="texto-progreso")
                    yield ProgressBar(show_eta=False, show_percentage=False, id="progreso")
                    yield Label(id="espacio2")
                    yield Label(id="alertas")
                yield Label("🔔 Los avisos con la app cerrada no están funcionando (v para reiniciarlos)", id="estado-avisos")
                yield Label(id="actualizacion")
            with VerticalScroll(id="panel-mimi"):
                yield Label(id="panel-titulo", classes="titulo-panel")
                yield Static(id="panel-dibujo")
                yield Static(id="panel-datos")
                yield Button("✎ Cambiar nombre", id="renombrar", variant="primary", compact=True)
                yield Label("Evolución", classes="subtitulo")
                for fila in (range(3), range(3, 6)):
                    with Horizontal(classes="evolucion"):
                        for i in fila:
                            yield Static(classes="etapa", id=f"etapa{i}")
                yield Label("Cómo gana XP", classes="subtitulo")
                yield Static(id="reglas")
        yield Footer()

    def on_mount(self) -> None:
        for tema in (MIMI_TEMA, OSCURO, CLARO):
            self.register_theme(tema)
        # Con la llegada de Mimi se estrena su tema; después se respeta el que elija la persona
        self.theme = "mimi"   # siempre primero: Textual arranca en "textual-dark" y no notaría nuestros colores
        if self.tema_guardado in TEMAS and not self.mimi_llega:
            self.theme = self.tema_guardado
        if self.mimi_llega:
            mascota.migrar(self.tareas, self.ahora())   # lo hecho antes no da ni quita XP
        # Al cambiar de tema: guardarlo y redibujar (los colores de los avisos dependen del tema)
        self.watch(self, "theme", self.tema_cambiado, init=False)

        tabla = self.query_one(DataTable)
        self.refrescar()
        self.marcar_vencidas_avisadas()
        self.mostrar_estado_avisos()
        tabla.focus()
        self.push_screen(Bienvenida(), self.al_cerrar_bienvenida)
        self.tic()
        self.set_interval(0.5, self.tic)                 # reloj y animación de Mimi
        self.set_interval(60, self.revisar_vencimientos)  # revisa cada minuto
        if self.buscar_version:
            # En segundo plano: la app no se congela aunque GitHub tarde o no haya internet
            self.run_worker(self.consultar_version, thread=True, exit_on_error=False)

        if self.aviso:
            self.notify(self.aviso, severity="warning", timeout=15)
        elif self.primera_vez:
            self.notify(f"¡Bienvenido! Tus tareas se guardarán en {self.archivo}", timeout=8)

    def check_action(self, action, parameters):
        # Con una ventana emergente abierta, los atajos de la tabla no actúan sobre lo que hay detrás
        if isinstance(self.screen, ModalScreen) and action in {
                "agregar", "editar", "completar", "eliminar", "estadisticas", "buscar", "avisos", "actualizar",
                "panel"}:
            return False
        if action == "actualizar" and not self.version_disponible:
            return False   # sin versión nueva, la tecla u no aparece ni hace nada
        return True

    def color(self, nombre):
        """Un color del tema actual (accent, primary, warning...)."""
        return getattr(self.current_theme, nombre, None) or getattr(MIMI_TEMA, nombre)

    def color_prioridad(self, prioridad):
        # Puntos y barras, no textos: usan los tonos vivos originales de cada tema. Alta es siempre rosa.
        tema = BUILTIN_THEMES.get(self.theme, MIMI_TEMA)
        return {"Alta": MIMI_TEMA.accent, "Media": tema.warning, "Baja": tema.success}[prioridad]

    # ---------- Aviso de versión nueva ----------
    def consultar_version(self) -> None:
        """Corre en un hilo aparte."""
        nueva = self.buscar_version(VERSION, self.archivo.parent)
        if nueva:
            self.call_from_thread(self.mostrar_actualizacion, nueva)

    def mostrar_actualizacion(self, nueva) -> None:
        self.version_disponible = nueva
        linea = self.query_one("#actualizacion", Label)
        linea.update(f"⬆️  Versión {nueva} disponible (tienes la {VERSION}): tecla u para actualizar")
        linea.display = True
        self.refresh_bindings()
        if self.inicio_terminado:   # si la bienvenida sigue abierta, se avisa al cerrarla
            self.avisar_actualizacion()

    def avisar_actualizacion(self) -> None:
        self.notify(f"Hay una versión nueva: {self.version_disponible}. Presiona u para actualizar.",
                    title="⬆️ Actualización disponible", timeout=12)

    def action_actualizar(self) -> None:
        if self.version_disponible:
            self.push_screen(VentanaActualizacion(self.version_disponible))

    def actualizacion_instalada(self, nueva) -> None:
        """Ya se instaló: la tecla u desaparece y la línea de abajo recuerda volver a abrir la app."""
        self.version_disponible = None
        self.refresh_bindings()
        self.query_one("#actualizacion", Label).update(
            f"✓ Versión {nueva} instalada: cierra la app (tecla q) y ábrela de nuevo para usarla")

    # ---------- Guardar ----------
    def guardar(self) -> None:
        try:
            datos.guardar({"tareas": self.tareas, "ultimo_id": self.ultimo_id, "tema": self.theme,
                           "avisos_segundo_plano": self.avisos_segundo_plano, "mascota": self.mimi}, self.archivo)
        except OSError as error:
            self.notify(f"No se pudieron guardar las tareas: {error}", severity="error", timeout=15)

    # ---------- Mostrar datos ----------
    def color_aviso(self, nivel):
        return {fechas.VENCIDA: self.color("error"), fechas.URGENTE: self.color("warning"),
                fechas.PRONTO: self.color("secondary"), fechas.SIN_FECHA: "dim"}.get(nivel, "")

    def refrescar(self, seleccionar_id=None) -> None:
        """Vuelve a dibujar la tabla (ordenada por fecha límite y filtrada por la búsqueda),
        el detalle, la barra de progreso, el contador de avisos y a Mimi."""
        ahora = self.ahora()
        tabla = self.query_one(DataTable)
        fila_actual = tabla.cursor_row
        if seleccionar_id is None and (actual := self.tarea_seleccionada()):
            seleccionar_id = actual["id"]  # mantener seleccionada la misma tarea aunque cambie de lugar
        filtro = self.query_one("#buscar", Input).value.strip().lower()

        # Las que vencen antes van arriba; luego las que no tienen fecha; las completadas, al final
        ordenadas = sorted(self.tareas, key=lambda t: (t["estado"] == "Completada", t["vence"] is None,
                                                       fechas.leer(t["vence"]) or datetime.max, t["id"]))
        visibles = [t for t in ordenadas if filtro in t["nombre"].lower() or filtro in t["descripcion"].lower()]
        etiqueta = {fechas.VENCIDA: ("VENCIDA", f"bold #FFFFFF on {self.color('error')}"),
                    fechas.URGENTE: ("POR VENCER", f"bold {'#1B1330' if self.current_theme.dark else '#FFFFFF'} "
                                                   f"on {self.color('warning')}"),
                    fechas.PRONTO: ("·", f"bold {self.color('secondary')}")}

        # Redibujar no es "moverse" por la tabla: sin este prevent, el recuadro de abajo pasaría al detalle
        with tabla.prevent(DataTable.RowHighlighted):
            tabla.clear(columns=True)   # columnas nuevas: así el ancho del nombre se ajusta a la pantalla
            tabla.add_column("", key="marca", width=1)   # la barrita de la fila seleccionada
            for clave, titulo in [("nombre", "Nombre"), ("estado", "Estado"), ("prioridad", "Prior.")]:
                tabla.add_column(titulo, key=clave)
            tabla.add_column(Text("Aviso", justify="center"), key="aviso", width=ANCHO_ETIQUETA)
            tabla.add_column("Fecha límite", key="fecha")
            ancho = max(12, (tabla.size.width or 120) - 62)   # lo que dejan libre las otras 5 columnas
            for t in visibles:
                hecha = t["estado"] == "Completada"
                gris = "dim strike" if hecha else ""
                nivel = fechas.nivel(t, ahora)
                texto, estilo = etiqueta.get(nivel, ("—", "dim"))
                nombre = t["nombre"] if len(t["nombre"]) <= ancho else t["nombre"][:ancho - 1] + "…"
                tabla.add_row(
                    "",
                    Text(nombre, style=gris),
                    Text(t["estado"], style=gris or self.color("primary")),
                    Text.assemble(("● ", self.color_prioridad(t["prioridad"])), (t["prioridad"], gris)),
                    Text(f"{texto:^{ANCHO_ETIQUETA}}", style=estilo),
                    Text(fechas.formatear(t["vence"]), style=gris or self.color_aviso(nivel)),
                    key=str(t["id"]),
                )
            if tabla.row_count:
                ids_visibles = [str(t["id"]) for t in visibles]
                if str(seleccionar_id) in ids_visibles:
                    tabla.move_cursor(row=ids_visibles.index(str(seleccionar_id)))
                else:
                    tabla.move_cursor(row=min(fila_actual, tabla.row_count - 1))
        self.marcar_fila()

        completadas = sum(1 for t in self.tareas if t["estado"] == "Completada")
        self.query_one("#progreso", ProgressBar).update(total=max(len(self.tareas), 1), progress=completadas)
        porcentaje = completadas * 100 // len(self.tareas) if self.tareas else 0
        self.query_one("#texto-progreso", Label).update(f"Progreso {porcentaje}%")
        self.vencidas_ids = {t["id"] for t in self.tareas if fechas.nivel(t, ahora) == fechas.VENCIDA}
        self.mostrar_alertas(ahora)
        self.mostrar_detalle()
        self.dibujar_mimi()

    def marcar_fila(self) -> None:
        """La barrita de color a la izquierda de la fila seleccionada."""
        tabla = self.query_one(DataTable)
        if not tabla.row_count:
            self.fila_marcada = None
            return
        clave = tabla.coordinate_to_cell_key((tabla.cursor_row, 0)).row_key
        if self.fila_marcada is not None and self.fila_marcada != clave and self.fila_marcada in tabla.rows:
            tabla.update_cell(self.fila_marcada, "marca", "")
        tabla.update_cell(clave, "marca", Text("▌", style=self.color("accent")))
        self.fila_marcada = clave

    def mostrar_alertas(self, ahora) -> None:
        """Contador junto a la barra de progreso: '2 vencidas · 1 por vencer'."""
        vencidas, por_vencer = contar_avisos(self.tareas, ahora)
        texto = Text()
        if vencidas:
            texto.append(plural(vencidas, "vencida", "vencidas"), style=f"bold {self.color('error')}")
        if vencidas and por_vencer:
            texto.append("  ·  ", style="dim")
        if por_vencer:
            texto.append(f"{por_vencer} por vencer", style=f"bold {self.color('warning')}")
        if not texto and any(t["estado"] == "Pendiente" for t in self.tareas):
            texto.append("✓ Todo al día", style=self.color("success"))
        self.query_one("#alertas", Label).update(texto)

    def mostrar_detalle(self) -> None:
        """Descripción, fecha límite, recordatorios y prioridad de la tarea seleccionada
        (o una ayuda si no hay tareas)."""
        detalle = self.query_one("#detalle", Static)
        tarea = self.tarea_seleccionada()
        if tarea:
            ahora = self.ahora()
            nivel = fechas.nivel(tarea, ahora)
            if nivel == fechas.COMPLETADA:
                limite = f"fecha límite: {fechas.formatear(tarea['vence'])}" if tarea["vence"] else "sin fecha límite"
                vence = (f"✓ Completada · {limite}", self.color("success"))
            elif not tarea["vence"]:
                vence = ("Sin fecha límite", "dim")
            else:
                vence = (fechas.relativo(tarea["vence"], ahora), f"bold {self.color_aviso(nivel)}")
            avisar = [fechas.nombre_recordatorio(tarea["vence"], c).lower() for c in tarea["recordatorios"]]
            detalle.update(Text.assemble(
                (f"{tarea['nombre']}\n", f"bold {self.color('accent')}"),
                filas([
                    ("Descripción", tarea["descripcion"] or "—", ""),
                    ("Vence", *vence),
                    ("Recordarme", ", ".join(avisar) if avisar and nivel != fechas.COMPLETADA else "—", ""),
                    ("Prioridad", tarea["prioridad"], ""),
                ], self.color("secondary"))))
        elif self.tareas:
            filtro = self.query_one("#buscar", Input).value.strip()
            detalle.update(f"No se encontraron tareas con '{filtro}'.")
        else:
            detalle.update("No hay tareas todavía. Presiona [b]a[/b] para agregar la primera.")

    def tarea_seleccionada(self):
        tabla = self.query_one(DataTable)
        if tabla.row_count == 0:
            return None
        clave = tabla.coordinate_to_cell_key(tabla.cursor_coordinate).row_key.value
        # None si la fila es de una tarea que se acaba de eliminar (la tabla aún no se redibuja)
        return next((t for t in self.tareas if str(t["id"]) == clave), None)

    # ---------- Mimi ----------
    def cara_de_mimi(self):
        """(ánimo, frase). Feliz, parpadea de vez en cuando."""
        animo, frase = mascota.animo(self.tareas, self.ahora())
        if animo == "feliz" and self.paso % 10 == 0:
            animo = "parpadeo"
        return animo, frase

    def barra_xp(self, casillas):
        m = self.mimi
        if m["nivel"] >= mascota.NIVEL_MAXIMO:
            return Text.assemble(("▰" * casillas, self.color("warning")),
                                 ("  NIVEL MÁX.", f"bold {self.color('warning')}"))
        meta = mascota.xp_para_subir(m["nivel"])
        llenos = m["xp"] * casillas // meta
        return Text.assemble(("▰" * llenos, self.color("accent")), ("▱" * (casillas - llenos), self.color("primary")),
                             (f"  {m['xp']}/{meta} XP", self.color("primary")))

    def dibujar_mimi(self) -> None:
        """La tarjeta de abajo y, si está abierto, el panel."""
        m = self.mimi
        animo, frase = self.cara_de_mimi()
        self.query_one("#mimi-dibujo", Static).update(mascota.dibujar(m["nivel"], animo, self.paso, recortar=True))
        self.query_one("#mimi-frase", Label).update(frase)
        self.query_one("#mimi-nombre", Label).update(
            f"{m['nombre']} · Nv. {m['nivel']} · 🔥 racha de {plural(m['racha'], 'día', 'días')}")
        self.query_one("#mimi-xp", Label).update(self.barra_xp(10))
        if self.query_one("#panel-mimi").has_class("abierto"):
            self.dibujar_panel(animo)

    def dibujar_panel(self, animo) -> None:
        m = self.mimi
        forma = mascota.apariencia(m["nivel"])[1]
        self.query_one("#panel-titulo", Label).update(m["nombre"])
        self.query_one("#panel-dibujo", Static).update(mascota.dibujar(m["nivel"], animo, self.paso, recortar=True))
        siguiente = next((f"Nv. {a[0]} ({a[1].lower()})" for a in mascota.GRANDES if a[0] > m["nivel"]),
                         "¡forma final!")
        self.query_one("#panel-datos", Static).update(filas([
            ("Nivel", f"{m['nivel']} · {forma.lower()}", f"bold {self.color('secondary')}"),
            ("Experiencia", self.barra_xp(12), ""),
            ("Racha", f"🔥 {plural(m['racha'], 'día seguido', 'días seguidos')}", f"bold {self.color('warning')}"),
            ("Completadas", m["completadas"], "bold"),
            ("Agregadas", m["agregadas"], "bold"),
            ("Próximo cambio", siguiente, self.color("secondary")),
        ], self.color("primary")))
        for i, apar in enumerate(mascota.GRANDES):
            etapa = self.query_one(f"#etapa{i}", Static)
            alcanzada = m["nivel"] >= apar[0]
            etapa.set_class(not alcanzada, "bloqueada")
            dibujo = mascota.dibujar(apar=apar, paso=self.paso, destellos=False) if alcanzada else mascota.silueta()
            etapa.update(mascota.con_textos(dibujo, [(f"Nv. {apar[0]}", "")]))
        self.query_one("#reglas", Static).update(filas([
            ("Agregar una tarea", f"+{mascota.XP_AGREGAR} XP (máx. {mascota.MAX_AGREGAR_DIA} al día)",
             self.color("accent")),
            ("Completar una tarea", f"+{mascota.XP_COMPLETAR} XP", self.color("accent")),
            ("Completarla a tiempo", f"+{mascota.XP_A_TIEMPO} XP extra", self.color("accent")),
            ("Cada día de racha", f"+{mascota.XP_RACHA} XP", self.color("accent")),
            ("Tarea vencida", f"-{mascota.XP_VENCIDA} XP", self.color("error")),
        ], ""))

    def tic(self) -> None:
        """Cada medio segundo: el reloj y la animación de Mimi."""
        self.paso += 1
        try:
            self.query_one("#reloj", Label).update(self.ahora().strftime("%H:%M"))
            self.dibujar_mimi()
        except NoMatches:
            pass   # la app se está cerrando: la pantalla ya no existe

    def mostrar_mimi(self) -> None:
        try:
            self.query_one("#abajo", ContentSwitcher).current = "tarjeta-mimi"
        except NoMatches:
            pass   # el temporizador llegó con la app cerrándose

    def ver_detalle(self) -> None:
        """Al moverse por las tareas se ve su detalle; tras unos segundos quietos, vuelve Mimi."""
        self.query_one("#abajo", ContentSwitcher).current = "detalle"
        if self.volver_a_mimi:
            self.volver_a_mimi.stop()
        self.volver_a_mimi = self.set_timer(6, self.mostrar_mimi)

    def dar_xp(self, puntos, motivo) -> None:
        """Suma XP (si hay) y lo cuenta en una notificación. Al subir de nivel, Mimi aparece enseguida."""
        if not puntos:
            self.notify(motivo)
            return
        mensaje, subio = mascota.ganar(self.mimi, puntos, motivo)
        self.notify(mensaje, timeout=6 if subio else 4)
        if subio:
            self.mostrar_mimi()

    def revisar_mimi(self) -> None:
        """Al abrir y cada minuto: la racha del día y las tareas que se vencieron (quitan XP)."""
        if not self.inicio_terminado:
            return
        ahora = self.ahora()
        motivo = mascota.visitar(self.mimi, ahora.date())
        if motivo:
            self.dar_xp(mascota.XP_RACHA, f"🔥 {motivo}")
        vencidas = mascota.castigar_vencidas(self.mimi, self.tareas, ahora)
        if vencidas:
            self.notify(f"{self.mimi['nombre']} está triste: -{vencidas * mascota.XP_VENCIDA} XP por "
                        f"{plural(vencidas, 'tarea vencida', 'tareas vencidas')}.", severity="warning", timeout=8)
        if motivo or vencidas:
            self.guardar()
            self.dibujar_mimi()

    def action_panel(self) -> None:
        self.query_one("#panel-mimi").toggle_class("abierto")
        self.dibujar_mimi()

    def al_terminar_presentacion(self, nombre) -> None:
        self.mimi["nombre"] = nombre
        self.mimi["presentada"] = True
        self.guardar()
        self.dibujar_mimi()
        self.notify(f"¡{nombre} está listo para acompañarte! Presiona m para ver su panel.", timeout=6)
        self.terminar_inicio()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "renombrar":
            self.push_screen(CambiarNombre(self.mimi["nombre"]), self.al_renombrar)

    def al_renombrar(self, nombre) -> None:
        self.mimi["nombre"] = nombre
        self.guardar()
        self.dibujar_mimi()

    # ---------- Avisos de vencimiento ----------
    def al_cerrar_bienvenida(self, se_cerro_sola=None) -> None:
        if se_cerro_sola:
            self.ignorar_enter_hasta = monotonic() + 1
        if not self.mimi["presentada"]:
            self.push_screen(PresentacionMimi(self.mimi["nombre"], self.mimi["nivel"]),
                             self.al_terminar_presentacion)
        else:
            self.terminar_inicio()

    def terminar_inicio(self) -> None:
        self.inicio_terminado = True
        if self.version_disponible:
            self.avisar_actualizacion()
        self.resumen_inicial()
        self.revisar_mimi()
        self.revisar_recordatorios()   # incluye los que llegaron mientras la app estaba cerrada

    def resumen_inicial(self) -> None:
        """Al cerrar la bienvenida: avisar si hay tareas vencidas o por vencer."""
        vencidas, por_vencer = contar_avisos(self.tareas, self.ahora())
        partes = []
        if vencidas:
            partes.append(plural(vencidas, "tarea vencida", "tareas vencidas"))
        if por_vencer:
            partes.append(f"{plural(por_vencer, 'tarea', 'tareas')} por vencer en menos de 24 horas")
        if partes:
            self.notify("Tienes " + " y ".join(partes) + ".", title="Recordatorio",
                        severity="warning" if vencidas else "information", timeout=10)

    def revisar_vencimientos(self) -> None:
        """Se ejecuta cada minuto: redibuja (colores y tiempo restante) y avisa con un pitido
        si alguna tarea se acaba de vencer con la app abierta."""
        vigilante.marcar_app_abierta(self.archivo.parent)   # latido: el vigilante sigue en pausa
        antes = self.vencidas_ids
        self.refrescar()
        recien_vencidas = [t for t in self.tareas if t["id"] in self.vencidas_ids - antes]
        if recien_vencidas:
            self.bell()
            for tarea in recien_vencidas:
                self.notify(f"La tarea '{tarea['nombre']}' acaba de vencer.", title="⚠ Tarea vencida",
                            severity="error", timeout=15)
        self.marcar_vencidas_avisadas()
        self.revisar_mimi()   # racha si cambió el día y XP perdida por las que se vencieron
        self.mostrar_estado_avisos()
        self.revisar_recordatorios()

    def marcar_vencidas_avisadas(self) -> None:
        """Las vencidas que ya mostró la app quedan anotadas, para que el vigilante
        no las vuelva a notificar al cerrar la app."""
        ahora = self.ahora()
        cambio = False
        for tarea in self.tareas:
            if fechas.nivel(tarea, ahora) == fechas.VENCIDA and "vencio" not in tarea["avisados"]:
                tarea["avisados"] = sorted(set(tarea["avisados"]) | {"vencio"})
                cambio = True
        if cambio:
            self.guardar()

    # ---------- Avisos con la app cerrada (vigilante) ----------
    def vigilante_detenido(self):
        """Los avisos están activados, pero el vigilante (solo en la versión instalada) no está corriendo."""
        return (self.avisos_segundo_plano and getattr(sys, "frozen", False)
                and not vigilante.esta_corriendo(self.archivo.parent))

    def mostrar_estado_avisos(self) -> None:
        """La línea de abajo solo aparece si hay un problema."""
        self.query_one("#estado-avisos", Label).display = self.vigilante_detenido()

    def action_avisos(self) -> None:
        detenido = self.vigilante_detenido()
        if not detenido:  # activado pero detenido: v lo reinicia en vez de apagarlo
            self.avisos_segundo_plano = not self.avisos_segundo_plano
            self.guardar()
        mensaje = vigilante.configurar(self.avisos_segundo_plano)
        self.notify(mensaje)
        self.mostrar_estado_avisos()

    # ---------- Recordatorios ----------
    def revisar_recordatorios(self) -> None:
        """Pone en cola una ventana por cada tarea con un recordatorio que ya llegó."""
        if not self.inicio_terminado:
            return  # se revisan al cerrar la bienvenida (y la presentación de Mimi)
        ahora = self.ahora()
        en_cola = {t["id"] for t, _ in self.cola_recordatorios}
        hubo_cambios = False
        for tarea in self.tareas:
            codigos = fechas.recordatorios_que_tocan(tarea, ahora)
            if not codigos or tarea["id"] in en_cola:
                continue
            if codigos == ["pospuesto"]:
                tarea["posponer"] = None
                motivo = "pospuesto"
            else:
                tarea["avisados"] = sorted(set(tarea["avisados"]) | set(codigos))
                # Si se juntaron varios (app cerrada), solo se muestra el más reciente
                motivo = max(codigos, key=lambda c: fechas.momento_recordatorio(tarea["vence"], c))
            self.cola_recordatorios.append((tarea, motivo))
            hubo_cambios = True
        if hubo_cambios:
            self.guardar()   # así no se repiten al volver a abrir la app
            self.mostrar_siguiente_recordatorio()

    def mostrar_siguiente_recordatorio(self) -> None:
        if self.mostrando_recordatorio:
            return
        while self.cola_recordatorios:
            tarea, motivo = self.cola_recordatorios.pop(0)
            if tarea in self.tareas and tarea["estado"] == "Pendiente":  # pudo eliminarse o completarse
                break
        else:
            return
        self.mostrando_recordatorio = True
        self.bell()

        def al_cerrar(respuesta) -> None:
            self.mostrando_recordatorio = False
            if respuesta == "posponer":
                tarea["posponer"] = (self.ahora() + timedelta(minutes=10)).isoformat(timespec="minutes")
                self.notify(f"Te recuerdo '{tarea['nombre']}' en 10 minutos.")
            elif respuesta == "completar":
                self.completar_tarea(tarea)
            self.guardar()
            self.refrescar()
            self.mostrar_siguiente_recordatorio()

        self.push_screen(VentanaRecordatorio(tarea, motivo, self.ahora()), al_cerrar)

    def preparar_recordatorios(self, anterior, cambios) -> None:
        """Al crear o editar: los recordatorios cuyo momento ya pasó se dan por avisados
        (no tiene sentido sonar por algo de 'hace una semana'). Si cambió la fecha, se reinician."""
        misma_fecha = anterior is not None and anterior["vence"] == cambios["vence"]
        ya_avisados = set(anterior["avisados"]) if misma_fecha else set()
        conservar = set(cambios["recordatorios"]) | {"vencio"}   # "vencio": ya se avisó que venció
        nuevos = [c for c in cambios["recordatorios"] if not (misma_fecha and c in anterior["recordatorios"])]
        if cambios["vence"]:
            ya_avisados |= set(fechas.ya_pasados(cambios["vence"], nuevos, self.ahora()))
        cambios["avisados"] = sorted(ya_avisados & conservar)
        if not misma_fecha:
            cambios["posponer"] = None

    def tema_cambiado(self) -> None:
        self.guardar()
        self.refrescar()

    # ---------- Eventos ----------
    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "buscar":
            self.refrescar()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "buscar":
            self.query_one(DataTable).focus()

    def on_data_table_row_highlighted(self) -> None:
        # Solo llega cuando la persona se mueve (al redibujar se ignora): se muestra el detalle
        self.marcar_fila()
        self.mostrar_detalle()
        self.ver_detalle()

    def on_data_table_row_selected(self) -> None:
        # Enter, o un segundo clic sobre la fila ya seleccionada: marcar / desmarcar.
        # Un Enter para cerrar la bienvenida que llega justo tarde no debe completar una tarea.
        if monotonic() >= self.ignorar_enter_hasta:
            self.action_completar()

    # ---------- Acciones (atajos de teclado) ----------
    def action_agregar(self) -> None:
        def al_cerrar(nueva) -> None:
            if nueva:
                self.preparar_recordatorios(None, nueva)
                self.ultimo_id += 1
                tarea = {"id": self.ultimo_id, "estado": "Pendiente", "mimi": [], **nueva}
                self.tareas.append(tarea)
                self.no_castigar_si_ya_vencio(tarea)
                self.dar_xp(mascota.xp_agregar(self.mimi, self.ahora().date()),
                            f"Tarea '{nueva['nombre']}' agregada ✅")
                self.guardar()
                self.refrescar(seleccionar_id=self.ultimo_id)
        self.push_screen(FormularioTarea(), al_cerrar)

    def action_editar(self) -> None:
        tarea = self.tarea_seleccionada()
        if not tarea:
            return
        def al_cerrar(cambios) -> None:
            if cambios:
                self.preparar_recordatorios(tarea, cambios)
                tarea.update(cambios)
                self.no_castigar_si_ya_vencio(tarea)
                self.guardar()
                self.refrescar()
                self.notify(f"Tarea '{tarea['nombre']}' actualizada ✏️")
        self.push_screen(FormularioTarea(tarea), al_cerrar)

    def action_completar(self) -> None:
        tarea = self.tarea_seleccionada()
        if tarea:
            if tarea["estado"] == "Completada":
                tarea["estado"] = "Pendiente"
                self.notify(f"'{tarea['nombre']}' → Pendiente")
            else:
                self.completar_tarea(tarea)
            self.guardar()
            self.refrescar()

    def completar_tarea(self, tarea) -> None:
        """Marca la tarea como completada y da la XP (una sola vez por tarea)."""
        tarea["estado"] = "Completada"
        puntos = mascota.xp_completar(self.mimi, tarea, self.ahora())
        self.dar_xp(puntos, f"'{tarea['nombre']}' → Completada" + (". ¡Misión completada!" if puntos else ""))

    def no_castigar_si_ya_vencio(self, tarea) -> None:
        """Una tarea que se agrega (o edita) con una fecha ya pasada no le quita XP a Mimi."""
        if fechas.nivel(tarea, self.ahora()) == fechas.VENCIDA:
            mascota.marcar(tarea, "vencida")

    def action_eliminar(self) -> None:
        tarea = self.tarea_seleccionada()
        if not tarea:
            return
        def al_cerrar(confirmado) -> None:
            if confirmado:
                self.tareas.remove(tarea)
                self.guardar()
                self.refrescar()
                self.notify(f"'{tarea['nombre']}' eliminada 🗑", severity="warning")
        self.push_screen(Confirmar(f"¿Eliminar la tarea '{tarea['nombre']}'?"), al_cerrar)

    def action_estadisticas(self) -> None:
        self.push_screen(Estadisticas(self.tareas, self.archivo, self.ahora()))

    def action_buscar(self) -> None:
        self.query_one("#buscar", Input).focus()

    def action_volver_tabla(self) -> None:
        self.query_one(DataTable).focus()

    def action_cambiar_tema(self) -> None:
        # El cambio se guarda solo, gracias al watch de on_mount
        temas = list(TEMAS)
        self.theme = temas[(temas.index(self.theme) + 1) % len(temas)]
        self.notify(f"Tema: {TEMAS[self.theme]}")


def main():
    if "--version" in sys.argv:
        print(f"gestion-tareas {VERSION}")
        return
    # Órdenes que usan el instalador y el desinstalador
    if "--configurar-avisos" in sys.argv:   # aplica lo elegido en la app (por defecto: activados)
        info, _ = datos.cargar(apartar_danado=False)
        print(vigilante.configurar(info["avisos_segundo_plano"]))
        return
    if "--quitar-avisos" in sys.argv:       # desinstalar: quita el arranque automático y lo detiene
        print(vigilante.configurar(False))
        return
    if "--actualizar-a" in sys.argv:        # pruebas en GitHub: actualizar sin abrir la app
        version = sys.argv[sys.argv.index("--actualizar-a") + 1]
        try:
            print(instalador.actualizar(version))
        except instalador.ErrorActualizacion as error:
            sys.exit(f"No se pudo actualizar: {error}")
        return
    # Windows: el .exe descargado y abierto desde fuera de su carpeta se instala solo
    if instalador.WINDOWS and ("--instalar" in sys.argv or instalador.debe_instalarse()):
        sys.exit(instalador.instalar_windows(VERSION, interactivo="--instalar" not in sys.argv))
    if getattr(sys, "frozen", False):
        instalador.limpiar_viejos(Path(sys.executable).resolve().parent)   # restos de la última actualización
    try:
        GestorTareas().run()
    finally:
        vigilante.marcar_app_cerrada(datos.ARCHIVO.parent)   # el vigilante retoma


if __name__ == "__main__":
    main()
