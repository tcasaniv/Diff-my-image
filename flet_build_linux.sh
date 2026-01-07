#!/usr/bin/env bash

# --- CONFIGURACIÓN ---
VENV_DIR="venv"
VENV_ACTIVATE_SCRIPT="venv/bin/activate"
BUILD_DIR="build/linux"
# ---------------------

# Determinar comando de Python
PYTHON_CMD="python3"
if ! command -v python3 &> /dev/null; then
    PYTHON_CMD="python"
fi

# 1. Crear entorno si no existe
if [ ! -f "$VENV_ACTIVATE_SCRIPT" ]; then
    echo "Creando entorno virtual en '${VENV_DIR}'..."
    "$PYTHON_CMD" -m venv "$VENV_DIR" || { echo "Error creando venv"; exit 1; }
fi

# 2. Activar entorno
echo "Activando entorno virtual..."
source "$VENV_ACTIVATE_SCRIPT" || { echo "Error activando entorno"; exit 1; }

# 3. Instalar dependencias
echo "Comprobando dependencias..."
pip install -r requirements.txt || { echo "Error instalando dependencias"; exit 1; }

# 4. Compilar para Linux
echo "--------------------------------------------------"
echo "Iniciando compilación (flet build linux)..."
echo "--------------------------------------------------"
flet build linux

if [ $? -ne 0 ]; then
    echo "❌ Error: La compilación falló."
    exit 1
fi

# 5. APLICAR PARCHE AUTOMÁTICO PARA SCIKIT-IMAGE
# El problema: flet build elimina los archivos .pyi que skimage necesita.
# La solución: Copiarlos desde el venv original a la carpeta build.

echo "--------------------------------------------------"
echo "🔧 Aplicando parche para scikit-image (.pyi files)..."

# Detectar la versión de python dentro de venv (ej: python3.10, python3.12)
VENV_LIB_PATH=$(ls -d "$VENV_DIR/lib/"python* | head -n 1)
SRC_SKIMAGE="$VENV_LIB_PATH/site-packages/skimage"
DEST_SKIMAGE="$BUILD_DIR/site-packages/skimage"

if [ -d "$SRC_SKIMAGE" ] && [ -d "$DEST_SKIMAGE" ]; then
    # Usamos rsync si existe para copiar manteniendo la estructura de directorios
    if command -v rsync &> /dev/null; then
        echo "   Usando rsync para inyectar archivos .pyi..."
        rsync -a --include '*/' --include '*.pyi' --exclude '*' "$SRC_SKIMAGE/" "$DEST_SKIMAGE/"
        echo "✅ Parche aplicado correctamente."
    else
        # Fallback simple con cp (copia recursiva forzada si no hay rsync)
        echo "   Advertencia: rsync no encontrado. Usando cp..."
        cp -r "$SRC_SKIMAGE"/* "$DEST_SKIMAGE/" 2>/dev/null
        echo "✅ Parche aplicado (modo copia completa)."
    fi
else
    echo "⚠️ No se encontró la ruta de scikit-image en el build o en el venv."
    echo "   Si tu app no usa skimage, ignora esto."
fi

echo "--------------------------------------------------"
echo "🎉 Compilación finalizada exitosamente."
echo "📁 Ejecutable disponible en: ./$BUILD_DIR/diff_my_image"
echo "--------------------------------------------------"

exit 0