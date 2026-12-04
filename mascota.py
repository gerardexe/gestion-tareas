# ============================================================
# MIMI, LA MASCOTA
# ============================================================
# Sus dibujos (estilo "pancito") y sus reglas: experiencia (XP),
# niveles, racha diaria y tareas vencidas. Aquí no hay pantalla:
# la app solo llama a estas funciones y muestra lo que devuelven.
# ============================================================

from datetime import date, timedelta

from rich.text import Text

import fechas

# ===================== REGLAS =====================
NIVEL_MAXIMO = 50
XP_AGREGAR, MAX_AGREGAR_DIA = 10, 5
XP_COMPLETAR, XP_A_TIEMPO = 40, 20
XP_RACHA = 15
XP_VENCIDA = 10
LARGO_NOMBRE = 16


def xp_para_subir(nivel):
    """El nivel 1 pide 100 XP y cada nivel siguiente pide 5 más."""
    return 100 + 5 * (nivel - 1)


# ===================== DIBUJOS =====================
ANCHO = 15   # cuadrícula fija: todo se centra en la columna 8 (la nariz ω)
ALTO = 5

ROSA, CELESTE, LILA, PLATA, DORADO = "#FF7EB6", "#5FD4F4", "#B794F6", "#C9D1E0", "#FFD166"
ARCOIRIS = ["#FF7EB6", "#FFD166", "#6EE7B7", "#5FD4F4", "#B794F6"]

# (desde nivel, nombre, color, filas). Filas de largo impar y simétricas se centran solas;
# las de 15 de ancho (accesorios al costado) ya vienen ubicadas en la cuadrícula.
APARIENCIAS = [
    (1, "Gatito bebé", ROSA, [
        r"/\_/\ ",
        "( ·ω· )",
        '(")_(")']),
    (5, "Gatito con lazo", ROSA, [
        "♡",
        r"/\_/\ ",
        "( ^ω^ )",
        '(")_(")']),
    (10, "Gato aprendiz", CELESTE, [
        "▄▄▄▄▄▄▄",
        r"/▐█▌\ ",
        "( ^ω^ )",
        '(")▤(")']),
    (15, "Aprendiz con bufanda", CELESTE, [
        "▄▄▄▄▄▄▄",
        r"/▐█▌\ ",
        "( ^ω^ )",
        "≈≈≈≈≈",
        '(")▤(")']),
    (20, "Gato mago", LILA, [
        "★",
        r"/^\ ",
        r"/___\ ",
        "( ^ω^ )",
        '(")✦(")']),
    (25, "Mago con capa", LILA, [
        "★",
        r"/^\ ",
        r"/___\ ",
        "( ^ω^ )",
        r'/(")✦(")\ ']),
    (30, "Gato caballero", PLATA, [
        "▲",
        "▄███▄",
        "( ^ω^ )",
        '(")◈(")']),
    (35, "Caballero con espada", PLATA, [
        "▲",
        "▄███▄",
        "  ┼ ( ^ω^ )    ",
        '  │ (")◈(")    ']),
    (40, "Gato rey", DORADO, [
        "♦ ♦ ♦",
        "█▀█▀█",
        "( ^ω^ )",
        '(")♥(")']),
    (45, "Rey con cetro", DORADO, [
        "♦ ♦ ♦",
        "█▀█▀█",
        "    ( ^ω^ ) ◆  ",
        '    (")♥(") │  ']),
    (50, "Gato legendario", None, [
        ".-‾-.",
        r"/\_/\ ",
        "ʚ( ^ω^ )ɞ",
        r'\(")✧(")/']),
]
GRANDES = [a for a in APARIENCIAS if a[0] == 1 or a[0] % 10 == 0]   # los 6 grandes cambios

# Caras según el ánimo (todas de 7 de ancho, como la cara normal)
CARAS = {"feliz": "( ^ω^ )", "bebe": "( ·ω· )", "parpadeo": "( -ω- )",
         "susto": "(o Д o)", "triste": "( ;ω; )"}


def filas_centradas(filas, recortar=False):
    """Ubica las filas en la cuadrícula. recortar: sin líneas vacías de relleno arriba."""
    filas = [f if len(f) == ANCHO else f.rstrip() for f in filas]
    if not recortar:
        filas = [""] * (ALTO - len(filas)) + filas   # pegado abajo: todos "pisan" la misma línea
    return [f if len(f) == ANCHO else f.center(ANCHO) for f in filas]


def apariencia(nivel):
    """La apariencia que corresponde a un nivel (la última alcanzada)."""
    return [a for a in APARIENCIAS if nivel >= a[0]][-1]


def dibujar(nivel=1, animo="feliz", paso=0, recortar=False, apar=None, destellos=True):
    """El dibujo de Mimi con su color. animo: feliz, parpadeo, susto o triste. paso: animación del legendario."""
    desde, _, color, filas = apar or apariencia(nivel)
    cara = CARAS["bebe"] if desde == 1 and animo == "feliz" else CARAS.get(animo, CARAS["feliz"])
    filas = [f.replace("( ^ω^ )", cara).replace("( ·ω· )", cara) for f in filas]
    texto = Text()
    for n, fila in enumerate(filas_centradas(filas, recortar=recortar)):
        if color:
            texto.append(fila, style=color)
        else:  # legendario: arcoíris que se mueve y destellos que aparecen y desaparecen
            izq = "✦" if destellos and (n + paso) % 3 == 0 else " "
            der = "✦" if destellos and (n + paso + 1) % 3 == 0 else " "
            texto.append(izq, style=DORADO)
            texto.append(fila, style=f"bold {ARCOIRIS[(n + paso) % len(ARCOIRIS)]}")
            texto.append(der, style=DORADO)
        texto.append("\n")
    texto.rstrip()
    return texto


def silueta():
    """Etapa todavía no alcanzada: solo un signo de pregunta, en la misma cuadrícula."""
    return Text("\n".join([" " * ANCHO] * (ALTO - 2) + ["?".center(ANCHO), " " * ANCHO]))


def con_textos(dibujo, textos=()):
    """Une el dibujo con textos debajo, todo centrado sobre el mismo eje.
    Se centra con espacios a la izquierda: el widget debe mostrarse alineado a la izquierda
    (text-align: left) y centrado como bloque (content-align: center), así nada se tuerce."""
    lineas = dibujo.split("\n")
    ancho_dibujo = max(l.cell_len for l in lineas)
    total = max([ancho_dibujo] + [len(t) for t, _ in textos])
    margen = " " * ((total - ancho_dibujo) // 2)
    salida = Text()
    for linea in lineas:
        salida.append(margen)
        salida.append_text(linea)
        salida.append("\n")
    for texto, estilo in textos:
        salida.append(" " * ((total - len(texto)) // 2) + texto + "\n", style=estilo)
    salida.rstrip()
    return salida


# ===================== ESTADO =====================

def nueva(nivel=1):
    """Mimi recién llegada. Quien actualiza desde una versión anterior empieza en el Nv. 2."""
    return {"nombre": "Mimi", "nivel": nivel, "xp": 0, "racha": 0, "ultimo_dia": "", "semana_perdon": "",
            "dia_agregadas": "", "agregadas_hoy": 0, "completadas": 0, "agregadas": 0, "presentada": False}


def normalizar(guardada):
    """Lo leído del archivo, con cada campo del tipo correcto (si algo está mal, se usa el valor inicial)."""
    m = nueva()
    if isinstance(guardada, dict):
        for clave, inicial in m.items():
            valor = guardada.get(clave, inicial)
            if type(valor) is type(inicial):
                m[clave] = valor
    m["nombre"] = m["nombre"].strip()[:LARGO_NOMBRE] or "Mimi"
    m["nivel"] = min(max(m["nivel"], 1), NIVEL_MAXIMO)
    m["xp"] = 0 if m["nivel"] == NIVEL_MAXIMO else min(max(m["xp"], 0), xp_para_subir(m["nivel"]) - 1)
    for clave in ("racha", "agregadas_hoy", "completadas", "agregadas"):
        m[clave] = max(m[clave], 0)
    return m


def migrar(tareas, ahora):
    """Al llegar Mimi a una lista que ya existía: lo hecho antes no da ni quita XP
    (las completadas no suman otra vez y las vencidas no restan)."""
    for t in tareas:
        marcas = set(t["mimi"])
        if t["estado"] == "Completada":
            marcas.add("completada")
        if fechas.nivel(t, ahora) == fechas.VENCIDA:
            marcas.add("vencida")
        t["mimi"] = sorted(marcas)


def marcar(tarea, marca):
    tarea["mimi"] = sorted(set(tarea["mimi"]) | {marca})


# ===================== EXPERIENCIA =====================

def ganar(m, puntos, motivo):
    """Suma XP y sube de nivel las veces que haga falta. Devuelve (mensaje, subió_de_nivel)."""
    mensaje = f"{motivo} +{puntos} XP"
    nivel_antes = m["nivel"]
    m["xp"] += puntos
    while m["nivel"] < NIVEL_MAXIMO and m["xp"] >= xp_para_subir(m["nivel"]):
        antes = apariencia(m["nivel"])
        m["xp"] -= xp_para_subir(m["nivel"])
        m["nivel"] += 1
        despues = apariencia(m["nivel"])
        if despues != antes:
            cambio = "¡se transformó en" if despues[0] % 10 == 0 else "ganó un accesorio:"
            mensaje += f" · {m['nombre']} {cambio} {despues[1].lower()}!"
    if m["nivel"] == NIVEL_MAXIMO:
        m["xp"] = 0
    subio = m["nivel"] > nivel_antes
    if subio:
        mensaje += f" · ¡Nv. {m['nivel']}!"
    return mensaje, subio


def perder(m, puntos):
    """Nunca baja de nivel: la XP del nivel actual no pasa de 0."""
    m["xp"] = max(0, m["xp"] - puntos)


def xp_agregar(m, hoy):
    """XP por agregar una tarea: solo las 5 primeras del día."""
    m["agregadas"] += 1
    if m["dia_agregadas"] != hoy.isoformat():
        m["dia_agregadas"], m["agregadas_hoy"] = hoy.isoformat(), 0
    if m["agregadas_hoy"] >= MAX_AGREGAR_DIA:
        return 0
    m["agregadas_hoy"] += 1
    return XP_AGREGAR


def xp_completar(m, tarea, ahora):
    """XP por completar una tarea, una sola vez por tarea (desmarcar y volver a marcar no suma)."""
    if "completada" in tarea["mimi"]:
        return 0
    marcar(tarea, "completada")
    m["completadas"] += 1
    vence = fechas.leer(tarea["vence"])
    return XP_COMPLETAR + (XP_A_TIEMPO if vence and ahora <= vence else 0)


def castigar_vencidas(m, tareas, ahora):
    """Cada tarea que se vence quita 10 XP, una sola vez. Devuelve cuántas se vencieron."""
    nuevas = [t for t in tareas if fechas.nivel(t, ahora) == fechas.VENCIDA and "vencida" not in t["mimi"]]
    for t in nuevas:
        marcar(t, "vencida")
        perder(m, XP_VENCIDA)
    return len(nuevas)


def visitar(m, hoy):
    """Racha por abrir la app cada día. Si se falta un día, vuelve a empezar; pero se perdona
    1 día por semana. Devuelve el motivo para dar XP_RACHA, o "" si hoy ya se contó."""
    if m["ultimo_dia"] == hoy.isoformat():
        return ""
    try:
        ultimo = date.fromisoformat(m["ultimo_dia"])
    except ValueError:
        ultimo = None
    if ultimo and ultimo > hoy:
        return ""   # el reloj del computador se atrasó: no se toca la racha
    semana = "{}-{:02d}".format(*hoy.isocalendar()[:2])
    perdonado = False
    if ultimo and hoy - ultimo == timedelta(days=1):
        m["racha"] += 1
    elif ultimo and hoy - ultimo == timedelta(days=2) and m["semana_perdon"] != semana:
        m["racha"] += 1
        m["semana_perdon"] = semana
        perdonado = True
    else:
        m["racha"] = 1
    m["ultimo_dia"] = hoy.isoformat()
    dias = f"{m['racha']} día{'s' if m['racha'] != 1 else ''}"
    return f"Racha de {dias}" + (" (te perdoné el día que faltaste)" if perdonado else "") + "."


def animo(tareas, ahora):
    """(ánimo, frase): susto si algo vence en menos de 1 hora; triste si hay vencidas; si no, feliz."""
    vencen = [fechas.leer(t["vence"]) for t in tareas if t["estado"] == "Pendiente" and t["vence"]]
    urgentes = [v for v in vencen if timedelta(0) <= v - ahora < timedelta(hours=1)]
    if urgentes:
        minutos = max(1, int((min(urgentes) - ahora).total_seconds() // 60))
        return "susto", f"¡Quedan {minutos} min, tú puedes! ★"
    if any(v < ahora for v in vencen):
        return "triste", "Se nos pasó una tarea… ¿la terminamos?"
    if not tareas:
        return "feliz", "¡Agrega tu primera tarea con la tecla a! ★"
    return "feliz", "¡Vamos con todo hoy! ★"
