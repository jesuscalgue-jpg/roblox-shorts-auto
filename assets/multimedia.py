"""Localización de herramientas de audio y vídeo del pipeline."""
import glob
import os
import shutil


def encontrar_binario_multimedia(nombre: str) -> str | None:
    """Localiza ffmpeg o ffprobe en PATH (Linux/macOS/Windows) o WinGet local en Windows."""
    binario = shutil.which(nombre)
    if binario:
        return binario

    if os.name == "nt":
        exe = f"{nombre}.exe"
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        if local_appdata:
            link_winget = os.path.join(local_appdata, "Microsoft", "WinGet", "Links", exe)
            if os.path.exists(link_winget):
                return link_winget

            patron_pkg = os.path.join(
                local_appdata,
                "Microsoft",
                "WinGet",
                "Packages",
                "*FFmpeg*",
                "**",
                exe,
            )
            hallados = sorted(glob.glob(patron_pkg, recursive=True))
            if hallados:
                return hallados[-1]

    return None
