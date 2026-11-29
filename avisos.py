# ============================================================
# PUNTO DE ENTRADA DEL VIGILANTE (gestion-tareas-avisos)
# ============================================================
# Se compila aparte y sin ventana. No usa Textual, así que es
# un programa pequeño.
#   gestion-tareas-avisos              -> vigilar (bucle)
#   gestion-tareas-avisos --comprobar  -> sale con código 0 (para pruebas)
# ============================================================

import sys

import vigilante

if __name__ == "__main__":
    if "--comprobar" not in sys.argv:
        vigilante.ejecutar()
