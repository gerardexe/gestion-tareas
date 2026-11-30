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
# ============================================================

import sys
from datetime import datetime, timedelta

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import (Button, Checkbox, DataTable, Footer, Header, Input, Label, MaskedInput,
                             ProgressBar, Select, Static)

import datos
import fechas
import actualizaciones
import vigilante

VERSION = "2.3.1"

COLOR = {"Alta": "bold red", "Media": "yellow", "Baja": "green"}
ICONO = {"Alta": "🔴", "Media": "🟡", "Baja": "🟢"}
# "⚠️" lleva un marcador invisible de emoji: sin él, la app lo mide de 1 espacio pero
# muchas terminales lo dibujan de 2, y se pega al texto o desalinea las columnas.
ICONO_AVISO = {fechas.VENCIDA: "⚠️", fechas.URGENTE: "⏰"}

CELESTE = "#4FC3F7"   # bienvenida y bordes (el naranja queda solo para los avisos)
ROJO = "#FF5252"
NARANJA = "#FEA62B"

# Color de la fecha límite (y del detalle y el contador) según el aviso
ESTILO_FECHA = {
    fechas.VENCIDA: f"bold {ROJO}",
    fechas.URGENTE: f"bold {NARANJA}",
    fechas.PRONTO: CELESTE,
    fechas.SIN_FECHA: "dim",
    fechas.COMPLETADA: "strike dim",
}
# Columna "Aviso": etiquetas rellenas, del mismo ancho y centradas.
# VENCIDA: blanco sobre rojo. POR VENCER: negro sobre ámbar (para no confundirlas).
# Colores en hexadecimal: el "white"/"black" de la terminal cambia según cada terminal.
ANCHO_ETIQUETA = 12
ETIQUETA_AVISO = {
    fechas.VENCIDA: (f"{'VENCIDA':^{ANCHO_ETIQUETA}}", "bold #FFFFFF on #D32F2F"),
    fechas.URGENTE: (f"{'POR VENCER':^{ANCHO_ETIQUETA}}", "bold #000000 on #FFB300"),
    fechas.PRONTO: ("·", f"bold {CELESTE}"),
}
TEMAS = ["textual-dark", "tokyo-night", "dracula", "gruvbox", "nord", "catppuccin-latte", "textual-light"]


def plural(cantidad, singular, varios):
    return f"{cantidad} {singular if cantidad == 1 else varios}"


def contar_avisos(tareas, ahora):
    """Cuántas tareas están vencidas y cuántas vencen en menos de 24 horas."""
    niveles = [fechas.nivel(t, ahora) for t in tareas]
    return niveles.count(fechas.VENCIDA), niveles.count(fechas.URGENTE)


# ===================== VENTANAS EMERGENTES =====================

class Bienvenida(ModalScreen):
    """Presentación al iniciar. Se cierra con Enter, Espacio, Esc o un clic en cualquier parte."""

    BINDINGS = [("enter", "cerrar", "Comenzar"), ("space", "cerrar", "Comenzar"), ("escape", "cerrar", "Comenzar")]

    def compose(self) -> ComposeResult:
        estrellas = "★" * 46
        with Vertical(id="bienvenida"):
            yield Label(estrellas, classes="estrellas")
            yield Label("Bienvenido al Sistema de Gestión de Tareas", classes="titulo")
            yield Label("Desarrollado por: Gerardo Huarniz Vargas")
            yield Label(f"Versión {VERSION}", classes="nota")
            yield Label(estrellas, classes="estrellas")
            yield Label("Presiona Enter o haz clic para comenzar", classes="pista")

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
            yield Label("Descripción")
            yield Input(value=t["descripcion"], placeholder="Ej: Capítulos 3 y 4", id="descripcion")
            yield Label("Prioridad")
            yield Select([(f"{ICONO[p]} {p}", p) for p in datos.PRIORIDADES],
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
        errores = {"nombre": "La tarea necesita un nombre.", "descripcion": "La descripción no puede estar vacía."}
        for campo, mensaje in errores.items():
            entrada = self.query_one(f"#{campo}", Input)
            if not entrada.value.strip():
                self.notify(mensaje, severity="error")
                entrada.focus()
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
            "nombre": self.query_one("#nombre", Input).value.strip(),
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
            yield Label(Text(t["descripcion"], style="italic"))
            yield Label(Text(fechas.relativo(t["vence"], self.ahora), style=ESTILO_FECHA.get(nivel, "")),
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
    """Cómo actualizar a la versión nueva, con un botón para copiar el comando."""

    BINDINGS = [("escape", "cerrar", "Cerrar")]

    def __init__(self, nueva):
        super().__init__()
        self.nueva = nueva

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialogo", id="actualizacion-dialogo"):
            yield Label(f"⬆️  Hay una versión nueva: {self.nueva} (tienes la {VERSION})", classes="titulo")
            yield Label("Para actualizar, cierra la app (tecla q) y pega en la terminal:")
            yield Static(actualizaciones.COMANDO, id="comando")
            yield Label("Tus tareas no se pierden al actualizar.", classes="nota")
            with Horizontal(classes="botones"):
                yield Button("Copiar comando", variant="success", id="copiar")
                yield Button("Cerrar", variant="primary", id="cerrar")

    def on_mount(self) -> None:
        self.query_one("#copiar", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "copiar":
            # Dos vías: la del sistema (clip / pbcopy) y la de la terminal (Windows Terminal, iTerm, etc.)
            actualizaciones.copiar_al_portapapeles(actualizaciones.COMANDO)
            self.app.copy_to_clipboard(actualizaciones.COMANDO)
            self.notify("Comando copiado. Cierra la app y pégalo en la terminal.")
        self.dismiss()

    def action_cerrar(self) -> None:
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

        resumen = Text()
        resumen.append("Total de tareas:  ", style="bold").append(f"{total}\n")
        resumen.append("Completadas:      ", style="bold").append(f"{completadas}\n", style="green")
        resumen.append("Pendientes:       ", style="bold").append(f"{total - completadas}\n", style="yellow")
        resumen.append("  ⚠️ Vencidas:    ", style="bold").append(f"{vencidas}\n", style=ESTILO_FECHA[fechas.VENCIDA] if vencidas else "")
        resumen.append("  ⏰ Por vencer:  ", style="bold").append(f"{por_vencer}", style=ESTILO_FECHA[fechas.URGENTE] if por_vencer else "")
        resumen.append(" (menos de 24 h)\n", style="dim")
        resumen.append("Progreso general: ", style="bold").append(f"{porcentaje:.1f}%")

        por_prioridad = Text()
        for p in datos.PRIORIDADES:
            cantidad = sum(1 for t in self.tareas if t["prioridad"] == p)
            barra = "█" * round(cantidad / total * 20) if total else ""
            por_prioridad.append(f"{ICONO[p]} {p:<6} ").append(f"{barra:<20}", style=COLOR[p]).append(f" {cantidad}\n")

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


# ===================== APLICACIÓN PRINCIPAL =====================

class GestorTareas(App):
    TITLE = "Gestión de Tareas"
    SUB_TITLE = f"v{VERSION}"
    ENABLE_COMMAND_PALETTE = False  # sin el panel de Ctrl+P; los temas se cambian con la tecla t

    # El diseño se escribe con un lenguaje parecido a CSS
    CSS = """
    $celeste: #4FC3F7;
    #buscar  { margin: 1 2 0 2; }
    #tabla   { margin: 1 2 0 2; height: 1fr; }
    #detalle { margin: 1 2 0 2; height: auto; min-height: 3; padding: 0 1; border: round $primary; }
    #barra   { height: auto; margin: 1 2; }
    #barra Label { width: auto; padding-right: 1; }
    #alertas { margin-left: 2; }
    #estado-avisos { margin: 0 2; height: 1; }
    #actualizacion { margin: 0 2; height: 1; color: $celeste; text-style: bold; display: none; }
    #actualizacion-dialogo { width: 96; }
    #comando { background: $boost; padding: 0 1; margin: 1 0; }
    .fecha-hora { height: auto; }
    .fecha-hora MaskedInput { width: 1fr; }
    #fecha { margin-right: 1; }
    .recordatorios { grid-size: 3; grid-rows: 1; grid-gutter: 0 1; height: auto; margin-bottom: 1; }
    Bienvenida, FormularioTarea, Confirmar, Estadisticas, VentanaRecordatorio, VentanaActualizacion {
        align: center middle; }
    #recordatorio { width: 76; }
    #recordatorio .cuando { margin-top: 1; }
    #bienvenida { width: 54; height: auto; padding: 1 2; border: double $celeste; background: $surface; }
    #bienvenida Label { width: 100%; text-align: center; }
    #bienvenida .estrellas { color: $celeste; }
    #bienvenida .titulo { margin: 1 0 0 0; }
    #bienvenida .pista { margin-top: 1; color: $celeste; text-style: bold; }
    .dialogo   { width: 64; height: auto; max-height: 100%; overflow-y: auto;
                 padding: 1 2; border: thick $celeste; background: $surface; }
    .titulo    { text-style: bold; margin-bottom: 1; }
    .subtitulo { text-style: bold; margin-top: 1; }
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
        self.ahora = datetime.now   # las pruebas lo reemplazan para simular otra hora
        self.vencidas_ids = set()   # para detectar las tareas que se vencen con la app abierta
        self.cola_recordatorios = []        # (tarea, motivo) esperando su ventana
        self.mostrando_recordatorio = False
        # Aviso de versión nueva: solo en la versión instalada (desde el código o en las pruebas, no consulta)
        self.buscar_version = actualizaciones.version_nueva if getattr(sys, "frozen", False) else None
        self.version_disponible = None
        self.bienvenida_cerrada = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Input(placeholder="🔍 Buscar por nombre o descripción...  (tecla /)", id="buscar")
        # cursor_foreground_priority="renderable": en la fila seleccionada, los textos con color propio
        # (etiquetas de aviso, fechas, prioridades) conservan su color en vez de tomar el del tema
        yield DataTable(id="tabla", cursor_type="row", zebra_stripes=True, cursor_foreground_priority="renderable")
        yield Static(id="detalle")
        with Horizontal(id="barra"):
            yield Label("Progreso")
            yield ProgressBar(show_eta=False, id="progreso")
            yield Label(id="alertas")
        yield Label(id="estado-avisos")
        yield Label(id="actualizacion")
        yield Footer()

    def on_mount(self) -> None:
        if self.tema_guardado in self.available_themes:
            self.theme = self.tema_guardado
        # Al cambiar de tema: guardarlo y redibujar (los colores de los avisos dependen del tema)
        self.watch(self, "theme", self.tema_cambiado, init=False)

        tabla = self.query_one(DataTable)
        tabla.add_columns("ID", "Nombre", "Estado", "Prioridad")
        tabla.add_column(Text("Aviso", justify="center"), width=ANCHO_ETIQUETA)
        tabla.add_column("Fecha límite")
        self.refrescar()
        self.marcar_vencidas_avisadas()
        self.mostrar_estado_avisos()
        tabla.focus()
        self.push_screen(Bienvenida(), self.al_cerrar_bienvenida)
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
                "agregar", "editar", "completar", "eliminar", "estadisticas", "buscar", "avisos", "actualizar"}:
            return False
        if action == "actualizar" and not self.version_disponible:
            return False   # sin versión nueva, la tecla u no aparece ni hace nada
        return True

    # ---------- Aviso de versión nueva ----------
    def consultar_version(self) -> None:
        """Corre en un hilo aparte."""
        nueva = self.buscar_version(VERSION, self.archivo.parent)
        if nueva:
            self.call_from_thread(self.mostrar_actualizacion, nueva)

    def mostrar_actualizacion(self, nueva) -> None:
        self.version_disponible = nueva
        linea = self.query_one("#actualizacion", Label)
        linea.update(f"⬆️  Versión {nueva} disponible (tienes la {VERSION}): tecla u para ver cómo actualizar")
        linea.display = True
        self.refresh_bindings()
        if self.bienvenida_cerrada:   # si la bienvenida sigue abierta, se avisa al cerrarla
            self.avisar_actualizacion()

    def avisar_actualizacion(self) -> None:
        self.notify(f"Hay una versión nueva: {self.version_disponible}. Presiona u para ver cómo actualizar.",
                    title="⬆️ Actualización disponible", timeout=12)

    def action_actualizar(self) -> None:
        if self.version_disponible:
            self.push_screen(VentanaActualizacion(self.version_disponible))

    # ---------- Guardar ----------
    def guardar(self) -> None:
        try:
            datos.guardar({"tareas": self.tareas, "ultimo_id": self.ultimo_id, "tema": self.theme,
                           "avisos_segundo_plano": self.avisos_segundo_plano}, self.archivo)
        except OSError as error:
            self.notify(f"No se pudieron guardar las tareas: {error}", severity="error", timeout=15)

    # ---------- Mostrar datos ----------
    def refrescar(self, seleccionar_id=None) -> None:
        """Vuelve a dibujar la tabla (ordenada por fecha límite y filtrada por la búsqueda),
        el detalle, la barra de progreso y el contador de avisos."""
        ahora = self.ahora()
        tabla = self.query_one(DataTable)
        fila_actual = tabla.cursor_row
        if seleccionar_id is None and (actual := self.tarea_seleccionada()):
            seleccionar_id = actual["id"]  # mantener seleccionada la misma tarea aunque cambie de lugar
        filtro = self.query_one("#buscar", Input).value.strip().lower()

        # Las que vencen antes van arriba; luego las que no tienen fecha; las completadas, al final
        ordenadas = sorted(self.tareas, key=lambda t: (t["estado"] == "Completada", t["vence"] is None,
                                                       fechas.leer(t["vence"]) or datetime.max, t["id"]))

        tabla.clear()
        for t in ordenadas:
            if filtro in t["nombre"].lower() or filtro in t["descripcion"].lower():
                hecha = t["estado"] == "Completada"
                nivel = fechas.nivel(t, ahora)
                tabla.add_row(
                    str(t["id"]),
                    Text(t["nombre"], style="strike dim" if hecha else "bold"),
                    Text("✔ Completada", style="green") if hecha else Text("○ Pendiente"),
                    Text(f"{ICONO[t['prioridad']]} {t['prioridad']}", style=COLOR[t["prioridad"]]),
                    Text(*ETIQUETA_AVISO.get(nivel, ("", "")), justify="center"),
                    Text(fechas.formatear(t["vence"]), style=ESTILO_FECHA.get(nivel, "")),
                    key=str(t["id"]),
                )
        if tabla.row_count:
            ids_visibles = [str(t["id"]) for t in ordenadas
                            if filtro in t["nombre"].lower() or filtro in t["descripcion"].lower()]
            if str(seleccionar_id) in ids_visibles:
                tabla.move_cursor(row=ids_visibles.index(str(seleccionar_id)))
            else:
                tabla.move_cursor(row=min(fila_actual, tabla.row_count - 1))

        completadas = sum(1 for t in self.tareas if t["estado"] == "Completada")
        self.query_one("#progreso", ProgressBar).update(total=max(len(self.tareas), 1), progress=completadas)
        self.vencidas_ids = {t["id"] for t in self.tareas if fechas.nivel(t, ahora) == fechas.VENCIDA}
        self.mostrar_alertas(ahora)
        self.mostrar_detalle()

    def mostrar_alertas(self, ahora) -> None:
        """Contador junto a la barra de progreso: '⚠ 2 vencidas · ⏰ 1 por vencer'."""
        vencidas, por_vencer = contar_avisos(self.tareas, ahora)
        texto = Text()
        if vencidas:
            texto.append(f"⚠️ {plural(vencidas, 'vencida', 'vencidas')}", style=ESTILO_FECHA[fechas.VENCIDA])
        if vencidas and por_vencer:
            texto.append("  ·  ", style="dim")
        if por_vencer:
            texto.append(f"⏰ {por_vencer} por vencer", style=ESTILO_FECHA[fechas.URGENTE])
        if not texto and any(t["estado"] == "Pendiente" for t in self.tareas):
            texto.append("✔ Todo al día", style="green")
        self.query_one("#alertas", Label).update(texto)

    def mostrar_detalle(self) -> None:
        """Muestra la descripción y la fecha límite de la tarea seleccionada (o una ayuda si no hay tareas)."""
        detalle = self.query_one("#detalle", Static)
        tarea = self.tarea_seleccionada()
        if tarea:
            ahora = self.ahora()
            nivel = fechas.nivel(tarea, ahora)
            texto = Text()
            texto.append(tarea["nombre"], style="bold").append("\n")
            texto.append(tarea["descripcion"], style="italic").append("\n")
            if not tarea["vence"]:
                texto.append("Sin fecha límite", style="dim")
            elif nivel == fechas.COMPLETADA:
                texto.append(f"✔ Completada · fecha límite: {fechas.formatear(tarea['vence'])}", style="green")
            else:
                icono = {fechas.VENCIDA: "⚠️", fechas.URGENTE: "⏰"}.get(nivel, "📅")
                texto.append(f"{icono} {fechas.relativo(tarea['vence'], ahora)}", style=ESTILO_FECHA.get(nivel, ""))
                if tarea["recordatorios"]:
                    nombres = [fechas.nombre_recordatorio(tarea["vence"], c).lower() for c in tarea["recordatorios"]]
                    texto.append(f"\n🔔 Recordarme: {', '.join(nombres)}", style="dim")
            detalle.update(texto)
        elif self.tareas:
            filtro = self.query_one("#buscar", Input).value.strip()
            detalle.update(f"🔍 No se encontraron tareas con '{filtro}'.")
        else:
            detalle.update("No hay tareas todavía. Presiona [b]a[/b] para agregar la primera.")

    def tarea_seleccionada(self):
        tabla = self.query_one(DataTable)
        if tabla.row_count == 0:
            return None
        clave = tabla.coordinate_to_cell_key(tabla.cursor_coordinate).row_key.value
        # None si la fila es de una tarea que se acaba de eliminar (la tabla aún no se redibuja)
        return next((t for t in self.tareas if str(t["id"]) == clave), None)

    # ---------- Avisos de vencimiento ----------
    def al_cerrar_bienvenida(self, _=None) -> None:
        self.bienvenida_cerrada = True
        if self.version_disponible:
            self.avisar_actualizacion()
        self.resumen_inicial()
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
    def mostrar_estado_avisos(self) -> None:
        if not self.avisos_segundo_plano:
            texto = Text("🔕 Avisos con la app cerrada: desactivados  (v para activar)", style="dim")
        elif getattr(sys, "frozen", False) and not vigilante.esta_corriendo(self.archivo.parent):
            texto = Text("🔔 Avisos con la app cerrada: activados, pero el vigilante no está corriendo "
                         "(v para reiniciarlo)", style=f"bold {NARANJA}")
        else:
            texto = Text("🔔 Avisos con la app cerrada: activados  (v para desactivar)", style="dim")
        self.query_one("#estado-avisos", Label).update(texto)

    def action_avisos(self) -> None:
        detenido = (self.avisos_segundo_plano and getattr(sys, "frozen", False)
                    and not vigilante.esta_corriendo(self.archivo.parent))
        if not detenido:  # activado pero detenido: v lo reinicia en vez de apagarlo
            self.avisos_segundo_plano = not self.avisos_segundo_plano
            self.guardar()
        mensaje = vigilante.configurar(self.avisos_segundo_plano)
        self.notify(mensaje)
        self.mostrar_estado_avisos()

    # ---------- Recordatorios ----------
    def revisar_recordatorios(self) -> None:
        """Pone en cola una ventana por cada tarea con un recordatorio que ya llegó."""
        if isinstance(self.screen, Bienvenida):
            return  # se revisan al cerrar la bienvenida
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
                tarea["estado"] = "Completada"
                self.notify(f"'{tarea['nombre']}' → Completada")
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
        self.mostrar_detalle()

    def on_data_table_row_selected(self) -> None:
        # Enter, o un segundo clic sobre la fila ya seleccionada: marcar / desmarcar
        self.action_completar()

    # ---------- Acciones (atajos de teclado) ----------
    def action_agregar(self) -> None:
        def al_cerrar(nueva) -> None:
            if nueva:
                self.preparar_recordatorios(None, nueva)
                self.ultimo_id += 1
                self.tareas.append({"id": self.ultimo_id, "estado": "Pendiente", **nueva})
                self.guardar()
                self.refrescar(seleccionar_id=self.ultimo_id)
                self.notify(f"Tarea '{nueva['nombre']}' agregada ✅")
        self.push_screen(FormularioTarea(), al_cerrar)

    def action_editar(self) -> None:
        tarea = self.tarea_seleccionada()
        if not tarea:
            return
        def al_cerrar(cambios) -> None:
            if cambios:
                self.preparar_recordatorios(tarea, cambios)
                tarea.update(cambios)
                self.guardar()
                self.refrescar()
                self.notify(f"Tarea '{tarea['nombre']}' actualizada ✏️")
        self.push_screen(FormularioTarea(tarea), al_cerrar)

    def action_completar(self) -> None:
        tarea = self.tarea_seleccionada()
        if tarea:
            tarea["estado"] = "Pendiente" if tarea["estado"] == "Completada" else "Completada"
            self.guardar()
            self.refrescar()
            self.notify(f"'{tarea['nombre']}' → {tarea['estado']}")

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
        self.theme = TEMAS[(TEMAS.index(self.theme) + 1) % len(TEMAS)] if self.theme in TEMAS else TEMAS[0]
        self.notify(f"Tema: {self.theme}")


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
    try:
        GestorTareas().run()
    finally:
        vigilante.marcar_app_cerrada(datos.ARCHIVO.parent)   # el vigilante retoma


if __name__ == "__main__":
    main()
