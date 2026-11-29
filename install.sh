#!/bin/sh
# Instalador de gestion-tareas para Mac y Linux.
# Uso:
#   curl -fsSL https://raw.githubusercontent.com/gerardexe/gestion-tareas/main/install.sh | sh
# Instala la app y el vigilante de avisos, y activa los avisos con la app cerrada.
set -eu

case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)              plataforma=linux-x64 ;;
  Linux-aarch64|Linux-arm64) plataforma=linux-arm64 ;;
  Darwin-arm64)              plataforma=macos-arm64 ;;
  Darwin-x86_64)             plataforma=macos-x64 ;;
  *) echo "Sistema no soportado: $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

dir="$HOME/.local/bin"
mkdir -p "$dir"

# Detener el vigilante anterior (si hay) para reemplazarlo por la versión nueva
pkill -f gestion-tareas-avisos 2>/dev/null || true

# GESTION_TAREAS_ORIGEN: solo para pruebas, instala desde una carpeta local en vez de descargar
url="https://github.com/gerardexe/gestion-tareas/releases/latest/download"
echo "Descargando gestion-tareas..."
for programa in gestion-tareas gestion-tareas-avisos; do
  if [ -n "${GESTION_TAREAS_ORIGEN:-}" ]; then
    cp "$GESTION_TAREAS_ORIGEN/$programa-$plataforma" "$dir/$programa"
  else
    curl -fsSL "$url/$programa-$plataforma" -o "$dir/$programa"
  fi
  chmod +x "$dir/$programa"
done

# Avisos con la app cerrada: arranque automático + iniciar ahora (respeta si se apagaron en la app)
"$dir/gestion-tareas" --configurar-avisos || echo "(No se pudieron activar los avisos con la app cerrada.)"

case ":$PATH:" in
  *":$dir:"*)
    echo "Listo. Para usarlo escribe: gestion-tareas"
    ;;
  *)
    case "$(basename "${SHELL:-sh}")" in
      zsh)  rc="$HOME/.zshrc" ;;
      bash) if [ "$(uname -s)" = Darwin ]; then rc="$HOME/.bash_profile"; else rc="$HOME/.bashrc"; fi ;;
      *)    rc="$HOME/.profile" ;;
    esac
    grep -qs '.local/bin' "$rc" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$rc"
    echo "Listo. Cierra esta terminal, abre una nueva y escribe: gestion-tareas"
    ;;
esac
