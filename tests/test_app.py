"""
Pruebas automáticas de la app: un "robot" de Textual presiona teclas y hace clics.
Uso:  python tests/test_app.py
Usa un archivo de tareas temporal, así que no toca tus tareas reales.
"""
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from textual.widgets import DataTable, Static  # noqa: E402

from gestion_tareas import Bienvenida, Confirmar, Estadisticas, FormularioTarea, GestorTareas  # noqa: E402


async def escribir(pilot, texto):
    for letra in texto:
        await pilot.press("space" if letra == " " else letra)


def leer(archivo):
    return json.loads(archivo.read_text(encoding="utf-8"))


async def probar_todo(archivo):
    # ---- 1. Primera vez: sin tareas, sin archivo ----
    app = GestorTareas(archivo)
    async with app.run_test(size=(100, 32)) as pilot:
        # ---- 0. Bienvenida: aparece al iniciar, los atajos no actúan detrás, Enter la cierra ----
        await pilot.pause()
        assert isinstance(app.screen, Bienvenida)
        await pilot.press("a")
        assert isinstance(app.screen, Bienvenida), "un atajo atravesó la bienvenida"
        await pilot.press("enter")
        await pilot.pause()
        assert not isinstance(app.screen, Bienvenida)
        tabla = app.query_one(DataTable)
        assert app.focused is tabla
        assert tabla.row_count == 0
        assert "No hay tareas" in str(app.query_one("#detalle", Static).render())

        # ---- 2. Agregar: valida nombre y descripción vacíos ----
        await pilot.press("a")
        assert isinstance(app.screen, FormularioTarea)
        await pilot.click("#guardar")
        assert isinstance(app.screen, FormularioTarea), "aceptó nombre vacío"
        await escribir(pilot, "Estudiar Python")
        await pilot.press("enter")                      # pasa a descripción
        await pilot.press("enter")                      # descripción vacía
        assert isinstance(app.screen, FormularioTarea), "aceptó descripción vacía"
        await escribir(pilot, "capitulos 3 y 4")
        await pilot.press("enter")                      # guarda
        await pilot.pause()
        assert tabla.row_count == 1

        await pilot.press("a")
        await escribir(pilot, "Comprar pan")
        await pilot.press("enter")
        await escribir(pilot, "en la tienda")
        await pilot.click("#guardar")
        await pilot.pause()
        assert tabla.row_count == 2
        assert [t["nombre"] for t in leer(archivo)["tareas"]] == ["Estudiar Python", "Comprar pan"]

        # ---- 3. Completar con "c" y desmarcar con Enter ----
        await pilot.press("up")                         # fila 1: Estudiar Python
        await pilot.press("c")
        assert leer(archivo)["tareas"][0]["estado"] == "Completada"
        await pilot.press("enter")
        assert leer(archivo)["tareas"][0]["estado"] == "Pendiente"
        await pilot.press("c")

        # ---- 4. Editar con "e" ----
        await pilot.press("e")
        assert isinstance(app.screen, FormularioTarea)
        await pilot.press("end", "space")
        await escribir(pilot, "avanzado")
        await pilot.click("#guardar")
        await pilot.pause()
        assert leer(archivo)["tareas"][0]["nombre"] == "Estudiar Python avanzado"
        assert "capitulos 3 y 4" in str(app.query_one("#detalle", Static).render())

        # ---- 5. Con una ventana abierta, los atajos no actúan sobre la tabla ----
        await pilot.press("d")
        assert isinstance(app.screen, Confirmar)
        await pilot.press("c", "a")
        assert isinstance(app.screen, Confirmar)
        assert leer(archivo)["tareas"][0]["estado"] == "Completada"
        await pilot.press("escape")                     # Escape = No
        await pilot.pause()
        assert len(leer(archivo)["tareas"]) == 2

        # ---- 6. Buscar por descripción ----
        await pilot.press("slash")
        await escribir(pilot, "tienda")
        assert tabla.row_count == 1
        await pilot.press("escape")
        assert app.focused is tabla
        app.query_one("#buscar").value = ""
        await pilot.pause()
        assert tabla.row_count == 2

        # ---- 7. Estadísticas ----
        await pilot.press("s")
        assert isinstance(app.screen, Estadisticas)
        await pilot.press("s")
        assert not isinstance(app.screen, Estadisticas)

        # ---- 8. Tema ----
        await pilot.press("t")
        tema_elegido = app.theme
        assert leer(archivo)["tema"] == tema_elegido

        # ---- 9. Eliminar "Comprar pan" (id 2) ----
        tabla.move_cursor(row=tabla.get_row_index("2"))  # las completadas bajan al final: buscar por ID
        await pilot.press("d")
        await pilot.click("#si")
        await pilot.pause()
        assert [t["id"] for t in leer(archivo)["tareas"]] == [1]

    # ---- 10. Memoria: al volver a abrir, todo sigue ahí ----
    app = GestorTareas(archivo)
    async with app.run_test(size=(100, 32)) as pilot:
        # la bienvenida también se cierra con un clic en cualquier parte
        await pilot.pause()
        assert isinstance(app.screen, Bienvenida)
        await pilot.click(offset=(2, 2))
        await pilot.pause()
        assert not isinstance(app.screen, Bienvenida)
        assert app.query_one(DataTable).row_count == 1
        assert app.tareas[0]["estado"] == "Completada"
        assert app.theme == tema_elegido
        # el ID 2 se eliminó, pero no se reutiliza
        await pilot.press("a")
        await escribir(pilot, "Nueva")
        await pilot.press("enter")
        await escribir(pilot, "x")
        await pilot.press("enter")
        await pilot.pause()
        assert [t["id"] for t in leer(archivo)["tareas"]] == [1, 3]


async def probar_archivo_danado(carpeta):
    archivo = carpeta / "tareas.json"
    archivo.write_text("{esto no es json", encoding="utf-8")
    app = GestorTareas(archivo)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.tareas == [] and app.aviso
    copias = list(carpeta.glob("tareas-danado-*.json"))
    assert len(copias) == 1 and copias[0].read_text(encoding="utf-8") == "{esto no es json"


def probar_fechas():
    """Funciones de fechas.py, sin interfaz."""
    from datetime import datetime
    import fechas as f

    assert f.desde_formulario("05/12/2026", "18:30") == "2026-12-05T18:30"
    assert f.desde_formulario("05/12/2026", "") == "2026-12-05"
    assert f.desde_formulario("", "") is None
    for fecha, hora in [("31/02/2026", ""), ("05/12/", ""), ("05/12/2026", "25:70"), ("", "10:00")]:
        try:
            f.desde_formulario(fecha, hora)
            raise AssertionError(f"aceptó {fecha!r} {hora!r}")
        except ValueError:
            pass
    assert f.a_formulario("2026-12-05T18:30") == ("05/12/2026", "18:30")
    assert f.a_formulario("2026-12-05") == ("05/12/2026", "")
    assert f.formatear("2026-12-05T18:30") == "05 dic 2026 18:30"
    assert f.formatear("2026-01-09") == "09 ene 2026"
    assert f.formatear(None) == "—"

    ahora = datetime(2026, 11, 29, 12, 0)
    pendiente = lambda vence: {"estado": "Pendiente", "vence": vence}  # noqa: E731
    assert f.nivel(pendiente("2026-11-29T11:00"), ahora) == f.VENCIDA
    assert f.nivel(pendiente("2026-11-29T20:00"), ahora) == f.URGENTE
    assert f.nivel(pendiente("2026-11-29"), ahora) == f.URGENTE          # sin hora = hasta las 23:59
    assert f.nivel(pendiente("2026-12-01T10:00"), ahora) == f.PRONTO
    assert f.nivel(pendiente("2026-12-10"), ahora) == f.NORMAL
    assert f.nivel(pendiente(None), ahora) == f.SIN_FECHA
    assert f.nivel({"estado": "Completada", "vence": "2026-11-01"}, ahora) == f.COMPLETADA

    assert f.relativo("2026-11-29T18:00", ahora) == "Vence hoy a las 18:00 (en 6 horas)"
    assert f.relativo("2026-11-30T09:00", ahora) == "Vence mañana a las 09:00 (en 21 horas)"
    assert f.relativo("2026-11-29T11:00", ahora) == "Venció hoy a las 11:00 (hace 1 hora)"
    assert f.relativo("2026-11-28", ahora) == "Venció ayer (hace 12 horas)"
    assert f.relativo("2026-12-05", ahora) == "Vence el 05 dic 2026 (en 6 días)"
    assert f.relativo("2026-11-29T12:01", ahora) == "Vence hoy a las 12:01 (en 1 minuto)"


async def probar_vencimientos(archivo):
    """Columna de fecha, orden, colores, avisos, pitido y formulario con fecha."""
    from datetime import datetime

    tareas = [
        {"id": 1, "nombre": "Pagar luz", "descripcion": "x", "estado": "Pendiente", "prioridad": "Alta",
         "vence": "2026-11-29T11:00"},                                   # vencida
        {"id": 2, "nombre": "Informe", "descripcion": "x", "estado": "Pendiente", "prioridad": "Media",
         "vence": "2026-11-29T18:00"},                                   # vence en 6 h
        {"id": 3, "nombre": "Examen", "descripcion": "x", "estado": "Pendiente", "prioridad": "Alta",
         "vence": "2026-12-01T10:00"},                                   # en 2 días
        {"id": 4, "nombre": "Comprar pan", "descripcion": "x", "estado": "Pendiente", "prioridad": "Baja"},
        # ↑ sin "vence": como las tareas guardadas por versiones anteriores
        {"id": 5, "nombre": "Viejo", "descripcion": "x", "estado": "Completada", "prioridad": "Baja",
         "vence": "2026-11-01"},                                         # completada: sin avisos, al final
        {"id": 6, "nombre": "Reunion", "descripcion": "x", "estado": "Pendiente", "prioridad": "Media",
         "vence": "2026-11-29T12:01"},                                   # vence en 1 minuto
    ]
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps({"tareas": tareas, "ultimo_id": 6}), encoding="utf-8")

    reloj = [datetime(2026, 11, 29, 12, 0)]
    avisos, pitidos = [], []
    app = GestorTareas(archivo)
    app.ahora = lambda: reloj[0]
    app.notify = lambda mensaje, **_: avisos.append(mensaje)
    app.bell = lambda: pitidos.append(1)

    async with app.run_test(size=(110, 34)) as pilot:
        tabla = app.query_one(DataTable)
        await pilot.press("enter")                      # cerrar bienvenida
        await pilot.pause()

        # Resumen al abrir
        assert any("1 tarea vencida y 2 tareas por vencer" in a for a in avisos), avisos

        # Orden: por fecha; sin fecha después; completadas al final
        orden = [tabla.coordinate_to_cell_key((fila, 0)).row_key.value for fila in range(tabla.row_count)]
        assert orden == ["1", "6", "2", "3", "4", "5"], orden

        # Columna "Aviso" (ícono aparte) y columna "Fecha límite" con formato "05 dic 2026"
        aviso = lambda fila: str(tabla.get_cell_at((fila, 4)))  # noqa: E731
        celda = lambda fila: str(tabla.get_cell_at((fila, 5)))  # noqa: E731
        assert [aviso(f).strip() for f in range(6)] == ["VENCIDA", "POR VENCER", "POR VENCER", "·", "", ""]
        assert len(aviso(0)) == len(aviso(1))           # etiquetas del mismo ancho
        assert celda(0) == "29 nov 2026 11:00"
        assert celda(2) == "29 nov 2026 18:00"
        assert celda(3) == "01 dic 2026 10:00"
        assert celda(4) == "—"
        assert celda(5) == "01 nov 2026"                # completada: sin aviso

        # Contador y detalle
        alertas = str(app.query_one("#alertas").render())
        assert "1 vencida" in alertas and "2 por vencer" in alertas, alertas
        assert "Venció hoy a las 11:00 (hace 1 hora)" in str(app.query_one("#detalle").render())

        # Actualización en vivo: pasan 2 minutos y "Reunion" se vence -> un pitido y un aviso
        reloj[0] = datetime(2026, 11, 29, 12, 2)
        app.revisar_vencimientos()
        assert pitidos == [1] and any("'Reunion' acaba de vencer" in a for a in avisos)
        assert tabla.cursor_row == 0                    # la selección no salta
        assert aviso(1).strip() == "VENCIDA"
        app.revisar_vencimientos()                      # sin cambios: no vuelve a sonar
        assert pitidos == [1]

        # Formulario: fecha inválida se rechaza
        await pilot.press("a")
        await escribir(pilot, "Viaje")
        await pilot.press("enter")
        await escribir(pilot, "playa")
        await pilot.click("#fecha")
        await escribir(pilot, "31022026")
        await pilot.click("#guardar")
        await pilot.pause()
        assert isinstance(app.screen, FormularioTarea), "aceptó 31/02/2026"
        assert any("Fecha inválida" in a for a in avisos)

        # Fecha y hora válidas (Enter en fecha pasa a hora; Enter en hora guarda)
        await pilot.click("#fecha")
        await pilot.press("ctrl+a", "backspace")
        await escribir(pilot, "05122026")
        await pilot.press("enter")
        await escribir(pilot, "0930")
        await pilot.press("enter")
        await pilot.pause()
        assert not isinstance(app.screen, FormularioTarea)
        nueva = leer(archivo)["tareas"][-1]
        assert nueva["nombre"] == "Viaje" and nueva["vence"] == "2026-12-05T09:30", nueva
        assert app.tarea_seleccionada()["id"] == 7      # queda seleccionada la tarea nueva

        # Editar conserva la fecha en el formulario
        await pilot.press("e")
        assert app.screen.query_one("#fecha").value == "05/12/2026"
        assert app.screen.query_one("#hora").value == "09:30"
        await pilot.press("escape")

        # Sin paleta de comandos
        await pilot.press("ctrl+p")
        await pilot.pause()
        assert type(app.screen).__name__ != "CommandPalette"


def probar_logica_recordatorios():
    """Cuándo suena cada recordatorio y cuáles tocan, sin interfaz."""
    from datetime import datetime
    import fechas as f

    assert f.momento_recordatorio("2026-12-05T18:30", "1h") == datetime(2026, 12, 5, 17, 30)
    assert f.momento_recordatorio("2026-12-05T18:30", "1sem") == datetime(2026, 11, 28, 18, 30)
    assert f.momento_recordatorio("2026-12-05", "1dia") == datetime(2026, 12, 4, 9, 0)    # sin hora: 9:00
    assert f.momento_recordatorio("2026-12-05", "hora") == datetime(2026, 12, 5, 9, 0)    # "el mismo día"
    assert f.momento_recordatorio("2026-12-05", "1h") is None                             # no aplica
    assert f.nombre_recordatorio("2026-12-05", "hora") == "El mismo día"
    assert f.nombre_recordatorio("2026-12-05T18:30", "hora") == "A la hora"

    t = {"estado": "Pendiente", "vence": "2026-11-29T18:00", "recordatorios": ["1dia", "1h"],
         "avisados": [], "posponer": None}
    assert f.recordatorios_que_tocan(t, datetime(2026, 11, 29, 16, 30)) == ["1dia"]
    assert f.recordatorios_que_tocan({**t, "avisados": ["1dia"]}, datetime(2026, 11, 29, 16, 30)) == []
    assert f.recordatorios_que_tocan({**t, "avisados": ["1dia"]}, datetime(2026, 11, 29, 17, 0)) == ["1h"]
    assert f.recordatorios_que_tocan(t, datetime(2026, 11, 29, 18, 1)) == []              # ya venció
    assert f.recordatorios_que_tocan({**t, "estado": "Completada"}, datetime(2026, 11, 29, 17, 0)) == []
    pospuesta = {**t, "avisados": ["1dia"], "posponer": "2026-11-29T16:40"}
    assert f.recordatorios_que_tocan(pospuesta, datetime(2026, 11, 29, 16, 39)) == []
    assert f.recordatorios_que_tocan(pospuesta, datetime(2026, 11, 29, 16, 40)) == ["pospuesto"]
    assert f.ya_pasados("2026-11-29T18:00", ["1dia", "1h", "hora"], datetime(2026, 11, 29, 17, 30)) == ["1dia", "1h"]


async def probar_recordatorios(archivo):
    """Ventana de recordatorio, posponer, completar, avisos perdidos y casillas del formulario."""
    from datetime import datetime
    from textual.widgets import Checkbox
    from gestion_tareas import VentanaRecordatorio

    base = {"descripcion": "x", "prioridad": "Media", "avisados": [], "posponer": None}
    tareas = [
        {**base, "id": 1, "nombre": "Informe", "estado": "Pendiente", "vence": "2026-11-29T18:00",
         "recordatorios": ["1dia", "1h"]},                     # el de "1 día antes" llegó con la app cerrada
        {**base, "id": 2, "nombre": "Examen", "estado": "Pendiente", "vence": "2026-12-10T10:00",
         "recordatorios": ["1dia"]},                           # todavía no toca
        {**base, "id": 3, "nombre": "Viejo", "estado": "Completada", "vence": "2026-11-29T17:00",
         "recordatorios": ["1dia"]},                           # completada: no avisa
    ]
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps({"tareas": tareas, "ultimo_id": 3}), encoding="utf-8")

    reloj = [datetime(2026, 11, 29, 16, 30)]
    pitidos = []

    def nueva_app():
        app = GestorTareas(archivo)
        app.ahora = lambda: reloj[0]
        app.notify = lambda *a, **k: None
        app.bell = lambda: pitidos.append(1)
        return app

    app = nueva_app()
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("enter")                      # cerrar bienvenida
        await pilot.pause()
        # Recordatorio perdido (app cerrada) aparece al abrir, solo uno, con pitido
        assert isinstance(app.screen, VentanaRecordatorio) and app.screen.tarea["nombre"] == "Informe"
        assert app.screen.motivo == "1dia" and pitidos == [1]
        assert leer(archivo)["tareas"][0]["avisados"] == ["1dia"]       # guardado: no se repite

        # "Recordar en 10 min"
        await pilot.click("#posponer")
        await pilot.pause()
        assert not isinstance(app.screen, VentanaRecordatorio)
        assert leer(archivo)["tareas"][0]["posponer"] == "2026-11-29T16:40"
        reloj[0] = datetime(2026, 11, 29, 16, 39)
        app.revisar_vencimientos()
        await pilot.pause()
        assert not isinstance(app.screen, VentanaRecordatorio)          # todavía no
        reloj[0] = datetime(2026, 11, 29, 16, 41)
        app.revisar_vencimientos()
        await pilot.pause()
        assert isinstance(app.screen, VentanaRecordatorio) and app.screen.motivo == "pospuesto"

        # "Ya lo vi" (Esc)
        await pilot.press("escape")
        await pilot.pause()
        assert leer(archivo)["tareas"][0]["posponer"] is None

        # A las 17:00 toca "1 hora antes" -> "Marcar como completada"
        reloj[0] = datetime(2026, 11, 29, 17, 0)
        app.revisar_vencimientos()
        await pilot.pause()
        assert isinstance(app.screen, VentanaRecordatorio) and app.screen.motivo == "1h"
        await pilot.click("#completar")
        await pilot.pause()
        assert leer(archivo)["tareas"][0]["estado"] == "Completada"
        assert len(pitidos) == 3

        # Formulario: casillas por defecto según haya hora o no
        await pilot.press("a")
        await escribir(pilot, "Viaje")
        await pilot.press("enter")
        await escribir(pilot, "playa")
        casilla = lambda c: app.screen.query_one(f"#rec-{c}", Checkbox)  # noqa: E731
        assert casilla("1dia").disabled                                   # sin fecha: todo desactivado
        await pilot.click("#fecha")
        await escribir(pilot, "05122026")
        await pilot.pause()
        assert [c for c in ("1sem", "1dia", "1h", "15min", "hora") if casilla(c).value] == ["1dia", "hora"]
        assert str(casilla("hora").label) == "El mismo día" and casilla("1h").disabled
        await pilot.press("enter")                                        # pasa a la hora
        await escribir(pilot, "1830")
        await pilot.pause()
        assert [c for c in ("1sem", "1dia", "1h", "15min", "hora") if casilla(c).value] == ["1dia", "1h"]
        assert str(casilla("hora").label) == "A la hora" and not casilla("1h").disabled
        await pilot.click("#rec-15min")                                   # el usuario marca una más
        await pilot.click("#guardar")
        await pilot.pause()
        assert leer(archivo)["tareas"][-1]["recordatorios"] == ["1dia", "1h", "15min"]
        assert leer(archivo)["tareas"][-1]["avisados"] == []

        # Tarea que vence en 30 min: sus recordatorios de "1 día" y "1 hora" ya pasaron -> no suenan
        await pilot.press("a")
        await escribir(pilot, "Pronto")
        await pilot.press("enter")
        await escribir(pilot, "x")
        await pilot.click("#fecha")
        await escribir(pilot, "29112026")
        await pilot.press("enter")
        await escribir(pilot, "1730")
        await pilot.press("enter")
        await pilot.pause()
        assert leer(archivo)["tareas"][-1]["avisados"] == ["1dia", "1h"]
        app.revisar_vencimientos()
        await pilot.pause()
        assert not isinstance(app.screen, VentanaRecordatorio)

    # Al volver a abrir: nada se repite
    pitidos.clear()
    app = nueva_app()
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("enter")
        await pilot.pause()
        assert not isinstance(app.screen, VentanaRecordatorio) and pitidos == []


def probar_vigilante(carpeta):
    """El vigilante (avisos con la app cerrada), con un notificador falso: no muestra nada en pantalla."""
    import os
    import time
    from datetime import datetime
    import vigilante as v

    archivo = carpeta / "tareas.json"
    base = {"descripcion": "x", "prioridad": "Media", "estado": "Pendiente", "avisados": [], "posponer": None,
            "recordatorios": []}

    def preparar(tareas, **extra):
        archivo.write_text(json.dumps({"tareas": tareas, "ultimo_id": 99, **extra}), encoding="utf-8")

    def revisar(ahora):
        enviados = []
        resultado = v.revisar_una_vez(archivo, ahora, notificar=lambda t, m: enviados.append((t, m)))
        return resultado, enviados

    ahora = datetime(2026, 11, 29, 17, 0)

    # Recordatorio que llegó: notifica una vez y queda anotado
    preparar([{**base, "id": 1, "nombre": "Informe", "vence": "2026-11-29T18:00", "recordatorios": ["1dia", "1h"]}])
    _, enviados = revisar(ahora)
    assert enviados == [("🔔 Informe", "Vence hoy a las 18:00 (en 1 hora)")], enviados
    assert leer(archivo)["tareas"][0]["avisados"] == ["1dia", "1h"]
    assert revisar(ahora)[1] == []                                   # no se repite

    # Vencida hace menos de 24 h: notifica; hace más: se anota sin notificar
    preparar([{**base, "id": 1, "nombre": "Luz", "vence": "2026-11-29T16:00"},
              {**base, "id": 2, "nombre": "Vieja", "vence": "2026-11-20T10:00"}])
    _, enviados = revisar(ahora)
    assert enviados == [("⚠️ Tarea vencida: Luz", "Venció hoy a las 16:00 (hace 1 hora)")], enviados
    assert all("vencio" in t["avisados"] for t in leer(archivo)["tareas"])
    assert revisar(ahora)[1] == []

    # Muchos a la vez (computador recién encendido): una sola notificación agrupada
    preparar([{**base, "id": i, "nombre": f"T{i}", "vence": "2026-11-29T17:30", "recordatorios": ["1h"]}
              for i in range(1, 6)])
    _, enviados = revisar(ahora)
    assert enviados == [("🔔 Tienes 5 recordatorios", "T1, T2, T3, T4, T5")], enviados

    # Pospuesto desde la app
    preparar([{**base, "id": 1, "nombre": "Llamar", "vence": "2026-11-29T18:00", "posponer": "2026-11-29T16:55"}])
    _, enviados = revisar(ahora)
    assert enviados[0][0] == "🔔 Llamar (pospuesto)" and leer(archivo)["tareas"][0]["posponer"] is None

    # Completadas no avisan; avisos apagados desde la app -> None (el vigilante se detiene)
    preparar([{**base, "id": 1, "nombre": "Hecha", "estado": "Completada", "vence": "2026-11-29T16:00"}])
    assert revisar(ahora)[1] == []
    preparar([], avisos_segundo_plano=False)
    assert revisar(ahora)[0] is None

    # Archivo dañado: error, y el archivo queda intacto (lo resuelve la app)
    archivo.write_text("{dañado", encoding="utf-8")
    try:
        revisar(ahora)
        raise AssertionError("aceptó un archivo dañado")
    except ValueError:
        pass
    assert archivo.read_text(encoding="utf-8") == "{dañado"

    # Pausa mientras la app está abierta (latido de menos de 2,5 min)
    v.marcar_app_abierta(carpeta)
    assert v.app_abierta(carpeta)
    hace_5_min = time.time() - 300
    os.utime(carpeta / v.LATIDO_APP, (hace_5_min, hace_5_min))
    assert not v.app_abierta(carpeta)                                # la app se cerró de golpe
    v.marcar_app_cerrada(carpeta)
    assert not v.app_abierta(carpeta)

    # Un solo vigilante a la vez
    candado = v.tomar_candado(carpeta / v.CANDADO)
    assert candado and v.tomar_candado(carpeta / v.CANDADO) is None and v.esta_corriendo(carpeta)
    v.soltar_candado(candado)
    assert not v.esta_corriendo(carpeta)

    # Se cierra solo cuando se le pide (así borra su carpeta temporal); un pedido viejo no lo detiene al arrancar
    import threading
    preparar([])
    (carpeta / v.DETENER).touch()
    registrar, v.registrar_nombre_windows = v.registrar_nombre_windows, lambda: None
    hilo = threading.Thread(target=v.ejecutar, args=(archivo,), daemon=True)
    hilo.start()
    time.sleep(2.5)
    assert hilo.is_alive() and not (carpeta / v.DETENER).exists()   # borró el pedido viejo y sigue
    inicio = time.monotonic()
    assert v.pedir_detener(carpeta)
    hilo.join(1)
    assert not hilo.is_alive() and time.monotonic() - inicio < 3
    assert not (carpeta / v.DETENER).exists() and not v.esta_corriendo(carpeta)
    assert v.pedir_detener(carpeta)                                  # sin vigilante: no espera ni deja el pedido
    assert not (carpeta / v.DETENER).exists()
    v.registrar_nombre_windows = registrar

    # Desde el código fuente (no instalado) no toca el arranque automático del sistema
    assert v.configurar(True) == "El vigilante solo funciona en la versión instalada."


async def probar_app_y_vigilante(carpeta):
    """La app anota las vencidas que ya mostró: al cerrarla, el vigilante no las repite."""
    from datetime import datetime
    import vigilante as v

    archivo = carpeta / "tareas.json"
    archivo.write_text(json.dumps({"tareas": [
        {"id": 1, "nombre": "Luz", "descripcion": "x", "estado": "Pendiente", "prioridad": "Alta",
         "vence": "2026-11-29T16:00", "recordatorios": [], "avisados": [], "posponer": None}],
        "ultimo_id": 1}), encoding="utf-8")
    ahora = datetime(2026, 11, 29, 17, 0)
    app = GestorTareas(archivo)
    app.ahora = lambda: ahora
    app.notify = lambda *a, **k: None
    async with app.run_test() as pilot:
        assert v.app_abierta(carpeta)                               # la app avisó que está abierta
        await pilot.press("enter")
        await pilot.pause()
        assert "vencio" in leer(archivo)["tareas"][0]["avisados"]
        assert "Avisos con la app cerrada: activados" in str(app.query_one("#estado-avisos").render())
    v.marcar_app_cerrada(carpeta)
    enviados = []
    v.revisar_una_vez(archivo, ahora, notificar=lambda t, m: enviados.append(t))
    assert enviados == []                                            # sin aviso repetido


def probar_logica_actualizaciones(carpeta):
    """Comparar versiones y consultar GitHub como máximo una vez al día (con un GitHub falso)."""
    from datetime import date
    import actualizaciones as a

    consultas = []

    def github(respuesta):
        def consultar():
            consultas.append(1)
            return respuesta
        return consultar

    hoy, manana = date(2026, 11, 30), date(2026, 12, 1)
    assert a.version_nueva("2.3.0", carpeta, hoy, github("2.4.0")) == "2.4.0"
    assert a.version_nueva("2.3.0", carpeta, hoy, github("9.9.9")) == "2.4.0"   # mismo día: usa lo guardado
    assert len(consultas) == 1
    assert a.version_nueva("2.4.0", carpeta, hoy, github("2.4.0")) is None      # ya está al día
    assert a.version_nueva("2.10.0", carpeta, manana, github("2.9.0")) is None   # 2.10 > 2.9 (no es texto)
    assert len(consultas) == 2                                                    # otro día: consulta de nuevo
    (carpeta / a.CACHE).unlink()
    assert a.version_nueva("2.3.0", carpeta, hoy, github(None)) is None          # sin internet
    assert not (carpeta / a.CACHE).exists()                                      # y no se guarda nada
    assert a.version_nueva("2.3.0", carpeta, hoy, github("basura")) is None      # respuesta rara: se ignora


async def probar_aviso_actualizacion(carpeta):
    """Notificación al cerrar la bienvenida, línea fija abajo y tecla u con el botón Copiar."""
    import actualizaciones
    from gestion_tareas import VentanaActualizacion

    avisos, copiados = [], []
    original = actualizaciones.copiar_al_portapapeles
    actualizaciones.copiar_al_portapapeles = lambda texto: copiados.append(texto) or True  # no toca tu portapapeles
    try:
        # Con versión nueva
        app = GestorTareas(carpeta / "tareas.json")
        app.buscar_version = lambda actual, carpeta_: "9.9.9"
        app.notify = lambda mensaje, **_: avisos.append(mensaje)
        app.copy_to_clipboard = lambda texto: None
        async with app.run_test(size=(110, 34)) as pilot:
            await pilot.pause(0.3)                          # la consulta corre en un hilo aparte
            assert not any("9.9.9" in a for a in avisos)   # con la bienvenida abierta, todavía no avisa
            await pilot.press("enter")
            await pilot.pause()
            assert any("Hay una versión nueva: 9.9.9" in a for a in avisos), avisos
            linea = app.query_one("#actualizacion")
            assert linea.display and "Versión 9.9.9 disponible" in str(linea.render())
            await pilot.press("u")
            await pilot.pause()
            assert isinstance(app.screen, VentanaActualizacion)
            await pilot.click("#copiar")
            await pilot.pause()
            assert copiados == [actualizaciones.COMANDO] and not isinstance(app.screen, VentanaActualizacion)

        # Sin versión nueva: no hay línea, ni aviso, y la tecla u no hace nada
        avisos.clear()
        app = GestorTareas(carpeta / "tareas.json")
        app.buscar_version = lambda actual, carpeta_: None
        app.notify = lambda mensaje, **_: avisos.append(mensaje)
        async with app.run_test(size=(110, 34)) as pilot:
            await pilot.pause(0.3)
            await pilot.press("enter", "u")
            await pilot.pause()
            assert not app.query_one("#actualizacion").display
            assert not isinstance(app.screen, VentanaActualizacion)
            assert not any("versión nueva" in a for a in avisos)
    finally:
        actualizaciones.copiar_al_portapapeles = original


def probar_version():
    salida = subprocess.run([sys.executable, str(RAIZ / "gestion_tareas.py"), "--version"],
                            capture_output=True, text=True, check=True).stdout
    assert salida.startswith("gestion-tareas "), salida


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_todo(Path(tmp) / "uno" / "tareas.json"))
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_archivo_danado(Path(tmp)))
    probar_fechas()
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_vencimientos(Path(tmp) / "tareas.json"))
    probar_logica_recordatorios()
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_recordatorios(Path(tmp) / "tareas.json"))
    with tempfile.TemporaryDirectory() as tmp:
        probar_vigilante(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_app_y_vigilante(Path(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        probar_logica_actualizaciones(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(probar_aviso_actualizacion(Path(tmp)))
    probar_version()
    print("TODAS LAS PRUEBAS PASARON")
