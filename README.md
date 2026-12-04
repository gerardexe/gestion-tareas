# Sistema de Gestión de Tareas (To-Do List)

Aplicación de terminal para gestionar tareas personales: agregar, editar, completar, eliminar, buscar y ver estadísticas. Cada tarea puede tener **fecha y hora límite**, con avisos cuando se acerca o se pasa. Se usa con teclado o mouse, tiene temas de color y **guarda tus tareas automáticamente**. Te acompaña **Mimi**, una mascota que sube de nivel mientras avanzas con tus tareas.

**Autor:** Gerardo Huarniz Vargas

## Instalación (un solo comando)

No necesitas instalar Python ni nada más. Copia el comando de tu sistema, pégalo en la terminal y presiona Enter.

### Windows

Abre la **terminal** (tecla Windows → escribe `cmd` o `PowerShell` → Enter) y pega:

```
powershell -NoProfile -c "irm https://raw.githubusercontent.com/gerardexe/gestion-tareas/main/install.ps1 | iex"
```

Funciona tanto en el Símbolo del sistema (cmd) como en PowerShell. Al terminar, cierra la terminal y abre una nueva.

### Mac y Linux

Abre la **Terminal** y pega:

```sh
curl -fsSL https://raw.githubusercontent.com/gerardexe/gestion-tareas/main/install.sh | sh
```

Para **actualizar** a la última versión, vuelve a ejecutar el mismo comando (con la app cerrada). Tus tareas no se pierden. Desde la versión 2.3.0, la app revisa una vez al día si hay una versión nueva y te avisa; con la tecla `u` ves y copias el comando para actualizar. (La consulta a GitHub es anónima: solo pide el número de la última versión.)

## Uso

Escribe en la terminal:

```
gestion-tareas
```

En Windows también puedes abrirla desde el **menú Inicio** ("Gestión de Tareas").

> En Mac/Linux, si dice "command not found", cierra la terminal y abre una nueva.

| Tecla | Acción |
|---|---|
| `↑` `↓` o mouse | Moverse por las tareas |
| `a` | Agregar tarea |
| `e` | Editar la tarea seleccionada |
| `c`, `Enter` o clic sobre la tarea ya seleccionada | Marcar / desmarcar como completada |
| `d` | Eliminar (pide confirmación) |
| `/` | Buscar por nombre o descripción (`Esc` para volver) |
| `s` | Estadísticas |
| `t` | Cambiar el tema de color (Mimi, oscuro y claro) |
| `m` | Abrir / cerrar el panel de Mimi |
| `v` | Activar / desactivar los avisos con la app cerrada |
| `u` | Ver cómo actualizar (solo aparece si hay una versión nueva) |
| `q` | Salir |

### Fechas límite y avisos

Al agregar o editar una tarea puedes ponerle una fecha (`día/mes/año`) y una hora de 24 h; ambas son opcionales. Si pones la fecha sin hora, vence al final de ese día. Las tareas se ordenan por fecha: las que vencen antes van arriba, luego las que no tienen fecha y al final las completadas.

| Columna "Aviso" | Fecha | Significado |
|---|---|---|
| `VENCIDA` (blanco sobre rojo) | roja | Ya pasó la fecha |
| `POR VENCER` (oscuro sobre amarillo) | amarilla | Vence en menos de 24 horas |
| `·` | celeste | Vence en los próximos 3 días |
| — | gris tachada | Completada (sin avisos) |
| — | — | Sin fecha límite |

### Recordatorios

Al poner fecha a una tarea puedes elegir cuándo avisarte: **1 semana antes**, **1 día antes**, **1 hora antes**, **15 min antes** o **a la hora** (por defecto: 1 día y 1 hora antes). Si la tarea no tiene hora, los avisos son a las 9:00 (1 día antes y el mismo día). Cuando llega el momento aparece una ventana con tres opciones: **Ya lo vi**, **Recordar en 10 min** o **Marcar como completada**.

### Mimi, tu mascota

Abajo de la lista vive **Mimi**: muestra su ánimo, su nivel, su racha y su experiencia (XP). Al moverte por las tareas, ese recuadro muestra el detalle de la tarea seleccionada y, tras unos segundos, vuelve Mimi. Con la tecla `m` se abre su panel a la derecha, con todos sus datos, su evolución y el botón para **cambiarle el nombre**.

| Acción | XP |
|---|---|
| Agregar una tarea | +10 (máx. 5 al día) |
| Completar una tarea | +40 (una sola vez por tarea) |
| Completarla antes de su fecha límite | +20 extra |
| Abrir la app cada día (racha) | +15 |
| Dejar que una tarea se venza | −10 (y Mimi se pone triste) |

- Tiene **50 niveles**: cada 10 cambia por completo (gatito bebé → aprendiz → mago → caballero → rey → **legendario**) y cada 5 gana un accesorio. Nunca baja de nivel.
- La **racha** vuelve a empezar si faltas un día, pero te perdona 1 día por semana.
- La primera vez que abres la app, Mimi se presenta. Si vienes de una versión anterior, empieza en el **Nv. 2** de regalo, y lo que ya tenías hecho (completadas o vencidas) no suma ni resta XP.

### Avisos con la app cerrada

Al instalar se activa un pequeño **vigilante** que arranca solo con el computador. Aunque la app esté cerrada, te muestra una **notificación del sistema** cuando llega un recordatorio y cuando una tarea se vence. Mientras la app está abierta, el vigilante se pausa y te avisa la app con su ventana 🔔 (así no recibes avisos dobles). Abajo en la app se ve si están activos; se activan o desactivan con la tecla `v`.

- **Windows:** notificación en la esquina inferior derecha, con el nombre "Gestión de Tareas".
- **Mac:** Centro de notificaciones. La primera vez el Mac pide permiso para mostrarlas.
- **Linux:** notificaciones del escritorio (GNOME, KDE, etc.). Sin escritorio (servidores, WSL) no hay notificaciones.

Además: al abrir la app te recuerda cuántas tareas están vencidas o por vencer, junto a la barra de progreso hay un contador, el detalle muestra cuánto falta ("Vence mañana a las 18:00"), y si una tarea se vence con la app abierta se pone roja sola y suena un pitido.

Se ve mejor en una terminal moderna: Windows Terminal (viene en Windows 11), la Terminal de Mac o iTerm2, y cualquier terminal de Linux.

## ¿Dónde se guardan mis tareas?

En un archivo dentro de tu carpeta personal:

- **Windows:** `C:\Users\<tu usuario>\.gestion-tareas\tareas.json`
- **Mac/Linux:** `~/.gestion-tareas/tareas.json`

Para hacer una copia de seguridad, copia ese archivo.

## Desinstalar

Primero quita los avisos con la app cerrada (arranque automático y vigilante), luego el programa.

**Windows (cmd):**
```
"%LOCALAPPDATA%\Programs\gestion-tareas\gestion-tareas.exe" --quitar-avisos
rmdir /s /q "%LOCALAPPDATA%\Programs\gestion-tareas"
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Gesti*n de Tareas.lnk"
```

**Windows (PowerShell):**
```
& "$env:LOCALAPPDATA\Programs\gestion-tareas\gestion-tareas.exe" --quitar-avisos
Remove-Item -Recurse "$env:LOCALAPPDATA\Programs\gestion-tareas"
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Gesti*n de Tareas.lnk"
```

**Mac/Linux:**
```sh
~/.local/bin/gestion-tareas --quitar-avisos
rm ~/.local/bin/gestion-tareas ~/.local/bin/gestion-tareas-avisos
```

Esto quita el programa, pero deja tus tareas. Para borrarlas también, elimina la carpeta `.gestion-tareas` de tu carpeta personal.

---

### Para desarrolladores

```bash
pip install -r requirements.txt
python gestion_tareas.py        # ejecutar la app
python tests/test_app.py        # pruebas automáticas (no tocan tus tareas reales)
```

- `gestion_tareas.py`: la interfaz (Textual). `datos.py`: la memoria (JSON). `fechas.py`: fechas límite y recordatorios. `mascota.py`: Mimi (dibujos y reglas de XP). `vigilante.py` y `avisos.py`: el vigilante de avisos con la app cerrada.
- Publicar una versión nueva: actualiza `VERSION` en `gestion_tareas.py`, haz commit y luego `git tag vX.Y.Z && git push origin vX.Y.Z`. GitHub Actions prueba todo, compila la app y el vigilante para Windows, Mac y Linux, prueba instalar y desinstalar, y lo publica en *Releases*. Si `VERSION` no coincide con la etiqueta, la publicación se detiene.
- Probar en GitHub **sin publicar**: sube una rama que empiece con `prueba-` (por ejemplo `git push origin HEAD:prueba-avisos`).
