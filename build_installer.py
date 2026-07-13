import os
import subprocess
import sys
import time


def safe_remove(filepath, retries=5, delay=0.5):
    """Intenta eliminar un archivo con reintentos para evitar bloqueos temporales en Windows."""
    if not os.path.exists(filepath):
        return
    for i in range(retries):
        try:
            os.remove(filepath)
            return
        except PermissionError:
            time.sleep(delay)
    try:
        os.remove(filepath)
    except Exception as e:
        print(f"Advertencia: No se pudo eliminar el archivo temporal '{filepath}': {e}")

# --- CONFIGURACIÓN ---
APP_NAME = "Diff my image"
EXE_NAME = "diff_my_image.exe"  # Nombre del .exe generado por Flet en build\windows
INSTALLER_OUT_NAME = "Diff-my-image_Setup.exe"
# Ruta por defecto donde suele instalarse NSIS
NSIS_PATH = r"C:\Program Files (x86)\NSIS\makensis.exe"


def get_app_version():
    """Obtiene la versión del proyecto leyendo pyproject.toml (Single Source of Truth)"""
    try:
        with open("pyproject.toml", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("version"):
                    parts = line.split("=")
                    if len(parts) > 1:
                        return parts[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "0.1.0"  # Versión por defecto en caso de error


def create_nsis_script(version):
    # Rutas a recursos visuales (iconos e imágenes)
    icon_path = r"src\assets\icon.ico"
    license_path = r"LICENSE"
    
    # Comprobar si existen y preparar definiciones de NSIS
    nsis_visuals = ""
    if os.path.exists(icon_path):
        nsis_visuals += f'\n    !define MUI_ICON "{icon_path}"'
        nsis_visuals += f'\n    !define MUI_UNICON "{icon_path}"'
    
    # Configurar texto de bienvenida simplificado
    welcome_text = (
        "Diff my image es una herramienta de software con interfaz grafica que permite comparar imagenes y obtener de forma visual y precisa su porcentaje de similitud.$\\r$\\n$\\r$\\n"
        "Este asistente le guiará durante la instalacion del programa.$\\r$\\n$\\r$\\n"
        "Se recomienda cerrar todas las demas aplicaciones antes de continuar."
    )
    
    nsis_script_content = f"""
    Unicode true
    !include "MUI2.nsh"
    !include "FileFunc.nsh"

    Name "{APP_NAME}"
    OutFile "{INSTALLER_OUT_NAME}"
    InstallDir "$PROGRAMFILES\\{APP_NAME}"
    InstallDirRegKey HKLM "Software\\{APP_NAME}" "Install_Dir"
    RequestExecutionLevel admin

    ; Interfaz Gráfica (Modern UI)
    !define MUI_ABORTWARNING
    {nsis_visuals}
    
    ; Textos de Bienvenida Personalizados
    !define MUI_WELCOMEPAGE_TITLE "Bienvenido al Asistente de Instalación de {APP_NAME}"
    !define MUI_WELCOMEPAGE_TEXT "{welcome_text}"
    
    ; Páginas del instalador
    !insertmacro MUI_PAGE_WELCOME
    
    ; 1. Página de la Licencia del Proyecto
    !insertmacro MUI_PAGE_LICENSE "{license_path}"
    
    ; Mostrar opciones en la página de finalización (Finish Page)
    !define MUI_FINISHPAGE_RUN "$INSTDIR\\{EXE_NAME}"
    !define MUI_FINISHPAGE_RUN_TEXT "Ejecutar {APP_NAME} ahora"
    !define MUI_FINISHPAGE_SHOWREADME ""
    !define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
    !define MUI_FINISHPAGE_SHOWREADME_TEXT "Crear acceso directo en el Escritorio"
    !define MUI_FINISHPAGE_SHOWREADME_FUNCTION CrearAccesoDirectoEscritorio

    !insertmacro MUI_PAGE_DIRECTORY
    !insertmacro MUI_PAGE_INSTFILES
    !insertmacro MUI_PAGE_FINISH

    ; Páginas del desinstalador
    !insertmacro MUI_UNPAGE_CONFIRM
    !insertmacro MUI_UNPAGE_INSTFILES

    ; Idioma
    !insertmacro MUI_LANGUAGE "Spanish"

    Function CrearAccesoDirectoEscritorio
        CreateShortcut "$DESKTOP\\{APP_NAME}.lnk" "$INSTDIR\\{EXE_NAME}"
    FunctionEnd

    Section "Instalar"
        SetOutPath "$INSTDIR"
        
        ; Guardar ruta de instalación en el registro
        WriteRegStr HKLM "Software\\{APP_NAME}" "Install_Dir" "$INSTDIR"

        ; Copiar todos los archivos recursivamente desde la carpeta build\\windows
        File /r "build\\windows\\*"

        ; Crear el desinstalador
        WriteUninstaller "$INSTDIR\\uninstall.exe"

        ; Registrar en Agregar o Quitar Programas de Windows
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "DisplayName" "{APP_NAME}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "UninstallString" '"$INSTDIR\\uninstall.exe"'
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "DisplayIcon" "$INSTDIR\\{EXE_NAME}"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "Publisher" "tcasaniv"
        WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "DisplayVersion" "{version}"
        
        # Calcular tamaño estimado de instalación
        ${{GetSize}} "$INSTDIR" "/S=0K" $0 $1 $2
        IntFmt $0 "0x%08X" $0
        WriteRegDWORD HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" "EstimatedSize" "$0"

        ; Accesos directos en el menú de inicio
        CreateDirectory "$SMPROGRAMS\\{APP_NAME}"
        CreateShortcut "$SMPROGRAMS\\{APP_NAME}\\{APP_NAME}.lnk" "$INSTDIR\\{EXE_NAME}"
        CreateShortcut "$SMPROGRAMS\\{APP_NAME}\\Desinstalar.lnk" "$INSTDIR\\uninstall.exe"
    SectionEnd

    Section "Uninstall"
        ; Eliminar de Agregar o Quitar Programas de Windows
        DeleteRegKey HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}"
        DeleteRegKey HKLM "Software\\{APP_NAME}"

        ; Eliminar accesos directos
        Delete "$DESKTOP\\{APP_NAME}.lnk"
        Delete "$SMPROGRAMS\\{APP_NAME}\\{APP_NAME}.lnk"
        Delete "$SMPROGRAMS\\{APP_NAME}\\Desinstalar.lnk"
        RMDir "$SMPROGRAMS\\{APP_NAME}"

        ; Eliminar archivos instalados (recursivo)
        RMDir /r "$INSTDIR"
    SectionEnd
    """

    script_path = "installer_temp.nsi"
    with open(script_path, "w", encoding="utf-8-sig") as f:
        f.write(nsis_script_content)
    return script_path


def main():
    version = get_app_version()
    print(f"Versión detectada en pyproject.toml: {version}")

    if not os.path.exists("build/windows"):
        print(
            "Error: No se encontró la carpeta 'build/windows'. Ejecute 'flet build windows' primero (o use flet_build_windows.bat)."
        )
        sys.exit(1)

    if not os.path.exists(NSIS_PATH):
        print(
            f"Error: No se encontró NSIS en la ruta '{NSIS_PATH}'. Instálelo o configure la ruta correcta en el script."
        )
        sys.exit(1)

    print("Generando script de NSIS...")
    nsis_script = create_nsis_script(version)

    print("Compilando instalador de Windows con NSIS...")
    try:
        # Ejecutar makensis para compilar el instalador
        result = subprocess.run(
            [NSIS_PATH, nsis_script], check=True, capture_output=True, text=True
        )
        print(result.stdout)
        print(f"Instalador creado exitosamente: {INSTALLER_OUT_NAME}")
    except subprocess.CalledProcessError as e:
        print("Ocurrió un error al compilar con NSIS:")
        print(e.stderr)
    finally:
        # Limpieza del script temporal .nsi con reintentos
        safe_remove(nsis_script)


if __name__ == "__main__":
    main()
