@echo off
setlocal

set "VENV_DIR=venv"
set "ACTIVATE_SCRIPT=%VENV_DIR%\Scripts\activate.bat"
set "BUILD_DIR=build\windows"

rem Configurar Python para usar UTF-8 y evitar errores de codificacion
set PYTHONUTF8=1
set PYTHONIOENCODING=UTF-8

rem Verificar si Flutter esta en el PATH
where flutter >nul 2>nul
if errorlevel 1 (
    echo [!] Advertencia: No se encontro el comando 'flutter' en el PATH.
    echo     Asegurate de tener Flutter instalado y configurado en tu variable de entorno PATH
    echo     para que la compilacion de Flet se realice correctamente.
)

rem 1. Crear entorno virtual si no existe
if not exist "%ACTIVATE_SCRIPT%" (
    echo Entorno virtual no encontrado. Creando entorno en %VENV_DIR%...
    python -m venv %VENV_DIR%
    if errorlevel 1 (
        echo Error: No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
)

rem 2. Activar entorno virtual
call "%ACTIVATE_SCRIPT%"
if errorlevel 1 (
    echo Error: No se pudo activar el entorno virtual.
    pause
    exit /b 1
)

rem 3. Instalar dependencias
echo Comprobando e instalando dependencias...
pip install -r requirements.txt
if errorlevel 1 (
    echo Error al instalar dependencias.
    pause
    exit /b 1
)

rem 4. Compilar aplicación
echo --------------------------------------------------
echo Iniciando compilacion (flet build windows)...
echo --------------------------------------------------

rem Mover temporalmente icon.icns fuera de src para evitar error en Windows
if exist "src\assets\icon.icns" (
    move "src\assets\icon.icns" ".\icon.icns.bak"
)

flet build windows

rem Restaurar icon.icns si fue movido
if exist ".\icon.icns.bak" (
    move ".\icon.icns.bak" "src\assets\icon.icns"
)

if errorlevel 1 (
    echo.
    echo [X] Error: La compilacion fallo.
    pause
    exit /b 1
)

rem 5. APLICAR PARCHE PARA SCIKIT-IMAGE (.pyi files)
echo.
echo --------------------------------------------------
echo [!] Aplicando parche para scikit-image...
echo     Copiando archivos .pyi faltantes...
echo --------------------------------------------------

set "SRC_SKIMAGE=%VENV_DIR%\Lib\site-packages\skimage"
set "DEST_SKIMAGE=%BUILD_DIR%\site-packages\skimage"

if exist "%SRC_SKIMAGE%" (
    if exist "%DEST_SKIMAGE%" (
        rem Copia recursiva (/S) de todos los *.pyi, sobrescribiendo sin preguntar (/Y)
        xcopy "%SRC_SKIMAGE%\*.pyi" "%DEST_SKIMAGE%\" /S /Y
        echo.
        echo [OK] Parche aplicado correctamente.
    ) else (
        echo [!] No se encontro la carpeta de destino: %DEST_SKIMAGE%
        echo     Verifica si la compilacion genero la estructura esperada.
    )
) else (
    echo [!] No se encontro la carpeta fuente: %SRC_SKIMAGE%
    echo     Asegurate de que scikit-image este instalado en el venv.
)

echo.
echo --------------------------------------------------
echo [OK] Compilacion finalizada exitosamente!
echo [Folder] Busca tu aplicacion en: %BUILD_DIR%
echo --------------------------------------------------

pause