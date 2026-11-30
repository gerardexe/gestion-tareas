# Instalador de gestion-tareas para Windows.
# Uso (funciona en cmd y en PowerShell):
#   powershell -NoProfile -c "irm https://raw.githubusercontent.com/gerardexe/gestion-tareas/main/install.ps1 | iex"
# Instala la app y el vigilante de avisos, crea el acceso en el menú Inicio y activa los avisos.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # la barra de progreso hace muy lenta la descarga en PowerShell 5
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $dir = Join-Path $env:LOCALAPPDATA 'Programs\gestion-tareas'
    $app = Join-Path $dir 'gestion-tareas.exe'
    $avisos = Join-Path $dir 'gestion-tareas-avisos.exe'
    New-Item -ItemType Directory -Force -Path $dir | Out-Null

    # Windows no deja reemplazar un programa que está corriendo
    if (Get-Process gestion-tareas -ErrorAction SilentlyContinue) {
        throw 'Cierra la app gestion-tareas y vuelve a ejecutar este comando.'
    }
    # Pedirle al vigilante que se cierre solo, para que borre su carpeta temporal; si no responde
    # en 5 segundos (versiones anteriores a la 2.3.1), se cierra a la fuerza
    if (Get-Process gestion-tareas-avisos -ErrorAction SilentlyContinue) {
        New-Item -ItemType File -Force -Path (Join-Path $HOME '.gestion-tareas\detener-avisos') | Out-Null
        for ($i = 0; $i -lt 25 -and (Get-Process gestion-tareas-avisos -ErrorAction SilentlyContinue); $i++) {
            Start-Sleep -Milliseconds 200
        }
        Get-Process gestion-tareas-avisos -ErrorAction SilentlyContinue | Stop-Process -Force
        Start-Sleep -Milliseconds 500
    }

    # Borrar las carpetas temporales (_MEI...) que dejan los programas cerrados a la fuerza.
    # Solo las que nadie usa: si su python*.dll no se puede abrir, un programa la está usando y se deja.
    Get-ChildItem $env:TEMP -Directory -Filter '_MEI*' -ErrorAction SilentlyContinue | ForEach-Object {
        $dll = Get-ChildItem $_.FullName -Filter 'python*.dll' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($dll) {
            try {
                [IO.File]::Open($dll.FullName, 'Open', 'ReadWrite', 'None').Close()
                Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
            } catch {}
        }
    }

    # Solo para pruebas: instalar desde una carpeta local en vez de descargar
    $origen = $env:GESTION_TAREAS_ORIGEN
    $url = 'https://github.com/gerardexe/gestion-tareas/releases/latest/download'
    Write-Host 'Descargando gestion-tareas...'
    foreach ($par in @(@('gestion-tareas-windows-x64.exe', $app), @('gestion-tareas-avisos-windows-x64.exe', $avisos))) {
        if ($origen) { Copy-Item (Join-Path $origen $par[0]) $par[1] -Force }
        else { Invoke-WebRequest -UseBasicParsing -Uri "$url/$($par[0])" -OutFile $par[1] }
    }

    # Agregar la carpeta al PATH del usuario (permanente) y de esta terminal (inmediato)
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (($userPath -split ';') -contains $dir)) {
        $nuevo = if ($userPath) { "$userPath;$dir" } else { $dir }
        [Environment]::SetEnvironmentVariable('Path', $nuevo, 'User')
    }
    if (-not (($env:Path -split ';') -contains $dir)) { $env:Path += ";$dir" }

    # Acceso en el menú Inicio ("Gestión de Tareas"; la ó se arma con su código para no depender
    # de cómo PowerShell lea este archivo)
    $nombre = "Gesti$([char]0x00F3)n de Tareas"
    $acceso = (New-Object -ComObject WScript.Shell).CreateShortcut(
        (Join-Path ([Environment]::GetFolderPath('Programs')) "$nombre.lnk"))
    $acceso.TargetPath = $app
    $acceso.Description = $nombre
    $acceso.Save()

    # Avisos con la app cerrada: arranque automático + iniciar ahora (respeta si se apagaron en la app)
    & $app --configurar-avisos

    Write-Host ''
    Write-Host 'Listo. Para usarlo escribe: gestion-tareas' -ForegroundColor Green
    Write-Host "(o b$([char]0x00FA)scalo en el men$([char]0x00FA) Inicio como '$nombre')"
    Write-Host '(Si dice que no se reconoce, cierra esta terminal y abre una nueva.)'
}
