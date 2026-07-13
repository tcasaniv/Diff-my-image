import flet as ft
import os
import platform
import subprocess
import json
import csv
import io
import pathlib
from datetime import datetime

def get_version():
    """Obtiene la versión del archivo pyproject.toml (Single Source of Truth) o fallback."""
    # Intentar buscar pyproject.toml subiendo niveles (útil en modo desarrollo)
    curr_dir = os.path.dirname(os.path.abspath(__file__))
    for _ in range(3):
        pyproject_path = os.path.join(curr_dir, "pyproject.toml")
        if os.path.exists(pyproject_path):
            try:
                with open(pyproject_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip().startswith("version"):
                            parts = line.split("=")
                            if len(parts) > 1:
                                return "v" + parts[1].strip().strip('"').strip("'")
            except Exception:
                pass
        curr_dir = os.path.dirname(curr_dir)
    
    # Fallback si está congelado/empaquetado
    # El instalador o el proceso de build puede escribir la versión si se prefiere,
    # pero mantendremos un valor base actualizable.
    return "v1.1.1"

VERSION_APP = get_version()


def save_numpy_as_image(img_array, filename):
    """Guarda un array numpy (procesado) como imagen en el directorio de la app."""
    import numpy as np
    from PIL import Image as PILImage
    try:
        if img_array is None:
            return None
        
        # Asegurarse de que sea uint8 para PIL
        if img_array.dtype != np.uint8:
            if np.issubdtype(img_array.dtype, np.floating):
                 img_array_u8 = (np.clip(img_array, 0, 1) * 255).astype(np.uint8)
            else:
                 img_array_u8 = img_array.astype(np.uint8)
        else:
            img_array_u8 = img_array

        pil_img = PILImage.fromarray(img_array_u8)
        full_path = os.path.join(APP_FILES_DIR, filename)
        pil_img.save(full_path)
        return full_path
    except Exception as e:
        print(f"Error al guardar imagen {filename}: {e}")
        return None

# --- Constantes y Configuración ---
APP_TITLE = "Diff my image | Comparador de Imágenes"
DEFAULT_ALGORITHM = "SSIM"
ALGORITHMS_MAP = {
    "SSIM": None,
    "MSE": None
}
IMAGE_WIDTH = 300
IMAGE_HEIGHT = 300

def get_app_files_dir():
    """Retorna la ruta del directorio donde se guardarán los archivos del app."""
    home = os.path.expanduser("~")
    # En Windows, Linux y macOS usamos el mismo nombre de carpeta en el home del usuario
    # para cumplir con el requerimiento de "~/Diff-my-image-files"
    path = os.path.join(home, "Diff-my-image-files")
    
    if not os.path.exists(path):
        try:
            os.makedirs(path)
        except Exception as e:
            print(f"Error al crear el directorio de archivos: {e}")
            return "." # Fallback al directorio actual si falla
    return path

APP_FILES_DIR = get_app_files_dir()
HISTORY_FILE = os.path.join(APP_FILES_DIR, "history.json")
THEME_FILE = os.path.join(APP_FILES_DIR, "theme_preference.json")

# PLACEHOLDER_IMG_A_COLOR = "https://fakeimg.pl/600x400/1e88e5/ffffff?text=Imagen+A+Original&font=noto&font_size=30"
PLACEHOLDER_IMG_A_COLOR = "PLACEHOLDER_IMG_A_COLOR.png"
# PLACEHOLDER_IMG_B_COLOR = "https://fakeimg.pl/600x400/43a047/ffffff?text=Imagen+B+Original&font=noto&font_size=30"
PLACEHOLDER_IMG_B_COLOR = "PLACEHOLDER_IMG_B_COLOR.png"
# PLACEHOLDER_PENDING = "https://fakeimg.pl/600x400/757575/ffffff?text=Imagen+de+diferencias+pendiente&font=noto&font_size=30"
PLACEHOLDER_PENDING = "PLACEHOLDER_PENDING.png"

img1_file_path = None
img2_file_path = None
img1_proc_path = None
img2_proc_path = None
diff_image_path = None

# --- Funciones de Lógica de Imagen ---

def preprocess_image(image_array):
    """Convierte la imagen a float y escala de grises (1 canal) inmediatamente al cargar."""
    import numpy as np
    from skimage.util import img_as_float
    from skimage import color
    print("Iniciando preprocesamiento...")
    if image_array is None: return None
    img = img_as_float(image_array)

    if len(img.shape) == 3:
        canales = img.shape[2]
        if canales == 4:
            img = color.rgba2rgb(img)
            img = color.rgb2gray(img)
        elif canales == 3:
            img = color.rgb2gray(img)
        elif canales == 2:
            # Caso de 2 canales (ej: Gris + Alpha), tomamos solo el canal de intensidad
            img = img[:, :, 0]
        else:
            # Para cualquier otro número de canales inusual, intentamos convertir a gris si skimage lo permite
            # o simplemente tomamos el primer canal como fallback
            try:
                img = color.rgb2gray(img)
            except:
                img = img[:, :, 0]
    
    return img

def resize_image_if_needed(img_to_resize, reference_img_shape):
    """Redimensiona img_to_resize a reference_img_shape si no coinciden."""
    if img_to_resize.shape[:2] != reference_img_shape[:2]:
        from skimage import transform
        return transform.resize(img_to_resize, reference_img_shape[:2], anti_aliasing=True)
    return img_to_resize

def match_channels(img1, img2):
    """Verifica que ambas imágenes sean de 1 canal (ya deberían serlo por preprocess_image)."""
    # Esta función ahora es principalmente para mantener la estructura y reportar ajustes si hicieran falta
    # Aunque preprocess_image ya asegura 1 canal.
    return img1, img2, []

def calculate_similarity(img1_processed, img2_processed, algorithm_name):
    """Calcula la similitud/diferencia usando el algoritmo especificado."""
    if img1_processed is None or img2_processed is None:
        return None, "Error: Una o ambas imágenes no están cargadas."

    try:
        if algorithm_name == "SSIM":
            from skimage.metrics import structural_similarity as ssim_metric
            # Para SSIM, el data_range es importante. Nuestras imágenes son float [0,1]
            score = ssim_metric(img1_processed, img2_processed, data_range=1.0)
            # SSIM: más alto es más similar (0 a 1)
            return f"{score:.4f}", f"Índice de Similitud Estructural (SSIM): {score:.4f}"
        elif algorithm_name == "MSE":
            from skimage.metrics import mean_squared_error as mse_metric
            score = mse_metric(img1_processed, img2_processed)
            # MSE: más bajo es más similar (0 es idéntico)
            return f"{score:.4f}", f"Error Cuadrático Medio (MSE): {score:.4f}"
        else:
            return None, f"Error: Algoritmo '{algorithm_name}' no reconocido."
    except ValueError as e:
        return None, f"Error al calcular: {e}. Asegúrate de que las imágenes tengan dimensiones compatibles. (Shapes: Img1={img1_processed.shape}, Img2={img2_processed.shape})"
    except Exception as e:
        return None, f"Error desconocido durante el cálculo: {e}"

def generate_diff_image_display(img1_processed, img2_processed, output_path=None):
    """Genera una imagen de diferencias visuales, la guarda y devuelve como base64 y su path."""
    if img1_processed is None or img2_processed is None:
        return None, None

    import numpy as np
    import base64
    from io import BytesIO
    import matplotlib
    matplotlib.use('Agg') # Backend no interactivo para matplotlib en Flet
    import matplotlib.pyplot as plt

    h, w = img1_processed.shape[:2]

    # Opción 1: Diferencia absoluta simple
    # diff = np.abs(img1_processed - img2_processed)
    # diff_display = (diff * 255).astype(np.uint8) # Escalar a 0-255 para visualización

    # Opción 2: Usar SSIM para obtener la imagen de diferencias (más sofisticado)
    # El SSIM devuelve el score y opcionalmente la imagen de diferencias (gradiente)
    # Aquí usaremos una visualización más directa de las diferencias con matplotlib
    
    # Queremos que la imagen de salida tenga las mismas dimensiones en píxeles que la imagen original.
    # Para ello, configuramos figsize en pulgadas y luego guardamos con un dpi que nos dé los píxeles deseados.
    # Si queremos que 1 pulgada = 96 píxeles, entonces:
    base_dpi = 96 # DPI base para el cálculo de figsize
    fig_w_inches = w / (base_dpi/1.25)
    fig_h_inches = h / base_dpi

    fig, ax = plt.subplots(figsize=(fig_w_inches, fig_h_inches))
    # Calcular la diferencia absoluta y mostrarla con un colormap
    # Las diferencias serán más visibles si las normalizamos
    ax.set_axis_off()
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

    diff = img1_processed - img2_processed
    # Normalizar para el colormap, ej. -1 a 1 o 0 a 1 si tomamos abs
    # Usaremos un colormap divergente para mostrar diferencias positivas y negativas
    # 'bwr' (blue-white-red) o 'coolwarm' son buenas opciones
    # Normalizamos diff para que esté aproximadamente entre -0.5 y 0.5 para buen contraste
    # (asumiendo que las imágenes son similares, si no, los valores pueden ser mayores)
    
    # Para que el blanco sea "sin diferencia", centramos el rango del colormap
    # Si las imágenes son muy diferentes, la escala puede no ser óptima.
    # Un enfoque robusto es normalizar diff entre -max_abs_diff y +max_abs_diff
    max_abs_diff = np.max(np.abs(diff))
    if max_abs_diff == 0: max_abs_diff = 1 # Evitar división por cero si son idénticas

    cax = ax.imshow(diff, cmap='coolwarm', vmin=-max_abs_diff, vmax=max_abs_diff)
    ax.set_title("Diferencias (Azul/Rojo)")
    ax.axis('off') # Ocultar ejes
    fig.colorbar(cax) # Añadir barra de color

    # Guardar en buffer para la UI
    buf = BytesIO()
    plt.savefig(buf, format="png", bbox_inches='tight', dpi=base_dpi) # Usar el mismo DPI para guardar
    buf.seek(0)
    base64_img = base64.b64encode(buf.getvalue()).decode("utf-8")
    
    # Guardar en archivo si se especifica un path
    saved_path = None
    if output_path:
        try:
            # Asegurarse de que el directorio existe
            directory = os.path.dirname(output_path)
            if not os.path.exists(directory) and directory != '':
                os.makedirs(directory)
            
            plt.savefig(output_path, format="png", bbox_inches='tight', dpi=base_dpi)
            saved_path = output_path
            print(f"Imagen de diferencias guardada en: {output_path}")
        except Exception as e:
            print(f"Error al guardar la imagen de diferencias en '{output_path}': {e}")

    plt.close(fig) # Cerrar la figura para liberar memoria
    return base64_img, saved_path

def open_file_with_default_program(filepath):
    try:
        if not filepath or not os.path.exists(filepath):
            print(f"No se puede abrir: '{filepath}'. No es un archivo válido o no existe.")
            return False
        
        if platform.system() == 'Windows':
            os.startfile(filepath)
        elif platform.system() == 'Darwin':  # macOS
            subprocess.call(('open', filepath))
        elif platform.system() == 'Linux':
            subprocess.call(('xdg-open', filepath))
        else:
            raise NotImplementedError(f"Plataforma no soportada: {platform.system()}")
        return True
    except Exception as e:
        print(f"Error al abrir '{filepath}': {e}")
        return False

# --- Funciones de Historial ---

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error al cargar historial: {e}")
            return []
    return []

# --- Funciones de Tema ---

def detect_system_theme():
    """Detecta el tema del sistema (LIGHT o DARK)."""
    try:
        if platform.system() == 'Windows':
            import winreg
            registry_path = r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
            registry_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path)
            value, _ = winreg.QueryValueEx(registry_key, 'AppsUseLightTheme')
            return ft.ThemeMode.LIGHT if value == 1 else ft.ThemeMode.DARK
        elif platform.system() == 'Darwin':  # macOS
            import subprocess
            result = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], 
                                  capture_output=True, text=True)
            return ft.ThemeMode.DARK if 'Dark' in result.stdout else ft.ThemeMode.LIGHT
        else:  # Linux
            # En Linux, intentamos detectar via variables de entorno o configuración
            gtk_theme = os.environ.get('GTK_THEME', '').lower()
            if 'dark' in gtk_theme:
                return ft.ThemeMode.DARK
            return ft.ThemeMode.LIGHT
    except Exception as e:
        print(f"Error al detectar tema del sistema: {e}")
        return ft.ThemeMode.LIGHT  # Default a claro

def load_theme_preference():
    """Carga la preferencia de tema guardada, o detecta del sistema."""
    if os.path.exists(THEME_FILE):
        try:
            with open(THEME_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                theme_str = data.get("theme_mode", "auto")
                if theme_str == "light":
                    return ft.ThemeMode.LIGHT
                elif theme_str == "dark":
                    return ft.ThemeMode.DARK
                else:  # "auto"
                    return detect_system_theme()
        except Exception as e:
            print(f"Error al cargar preferencia de tema: {e}")
    
    # Si no hay archivo o hay error, detectar del sistema
    return detect_system_theme()

def save_theme_preference(theme_mode: ft.ThemeMode):
    """Guarda la preferencia de tema."""
    try:
        theme_str = "light" if theme_mode == ft.ThemeMode.LIGHT else "dark"
        with open(THEME_FILE, "w", encoding="utf-8") as f:
            json.dump({"theme_mode": theme_str}, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error al guardar preferencia de tema: {e}")

def save_history(history):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error al guardar historial: {e}")

def add_to_history(algorithm, result, img1_path, img2_path, diff_path, img1_proc_path=None, img2_proc_path=None):
    history = load_history()
    new_entry = {
        "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "algorithm": algorithm,
        "result": result,
        "img1": img1_path,
        "img2": img2_path,
        "img1_proc": img1_proc_path,
        "img2_proc": img2_proc_path,
        "diff": diff_path
    }
    history.insert(0, new_entry) # Agregar al inicio
    save_history(history)

def delete_from_history(index):
    history = load_history()
    if 0 <= index < len(history):
        history.pop(index)
        save_history(history)
        return True
    return False

# --- Componentes de UI y Lógica de Flet ---

def main(page: ft.Page):
    page.title = APP_TITLE
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    # Cargar tema guardado o detectar del sistema
    current_theme = load_theme_preference()
    page.theme_mode = current_theme
    page.scroll = None

    # Estado de la aplicación para guardar los datos
    app_state: dict = {
        "img1_raw": None,
        "img2_raw": None,
        "img1_processed": None,
        "img2_processed": None
    }

    status_text = ft.Text("")

    def show_status(message, color=ft.Colors.BLACK):
        status_text.value = message
        status_text.color = color
        page.update()

    async def on_image_picked(files, img_slot: int):
        if files and len(files) > 0:
            file_path = files[0].path
            try:
                global img1_file_path, img2_file_path
                from skimage import io as skimage_io
                img_array = skimage_io.imread(file_path)
                
                # Obtener dimensiones
                h, w = img_array.shape[:2]
                c = img_array.shape[2] if len(img_array.shape) > 2 else 1
                dims_str = f"Dimensiones: {w}x{h} ({c} canales)"

                print(f"Procesando imagen {img_slot} desde: {file_path}")
                processed_array = preprocess_image(img_array)
                
                # Obtener dimensiones del array PROCESADO (1 canal)
                h, w = processed_array.shape[:2]
                dims_str = f"Dimensiones: {w}x{h} (1 canal)"

                if img_slot == 1:
                    img1_file_path = file_path
                    app_state["img1_raw"] = img_array
                    app_state["img1_processed"] = processed_array
                    
                    # Guardar imagen procesada en el directorio de la app
                    processed_filename = f"processed_1_{os.path.basename(file_path)}"
                    global img1_proc_path
                    img1_proc_path = save_numpy_as_image(processed_array, processed_filename)

                    img_view1.src = numpy_array_to_base64_for_display(processed_array)
                    img1_dims_text.value = dims_str
                    show_status(f"Imagen 1 cargada y guardada en {APP_FILES_DIR}. {dims_str}", ft.Colors.GREEN)
                    print(f"DEBUG: Guardado img1. Shape: {processed_array.shape}")
                elif img_slot == 2:
                    img2_file_path = file_path
                    app_state["img2_raw"] = img_array
                    app_state["img2_processed"] = processed_array
                    
                    # Guardar imagen procesada en el directorio de la app
                    processed_filename = f"processed_2_{os.path.basename(file_path)}"
                    global img2_proc_path
                    img2_proc_path = save_numpy_as_image(processed_array, processed_filename)

                    img_view2.src = numpy_array_to_base64_for_display(processed_array)
                    img2_dims_text.value = dims_str
                    show_status(f"Imagen 2 cargada y guardada en {APP_FILES_DIR}. {dims_str}", ft.Colors.GREEN)
                    print(f"DEBUG: Guardado img2. Shape: {processed_array.shape}")
                
                # Limpiar resultados anteriores si se carga una nueva imagen
                result_text.value = ""
                diff_img_view.src = PLACEHOLDER_PENDING
            except Exception as ex:
                show_status(f"Error al cargar imagen {img_slot}: {ex}", ft.Colors.RED)
        else:
            show_status(f"No se seleccionó archivo para imagen {img_slot}.", ft.Colors.ORANGE)
        page.update()

    def numpy_array_to_base64_for_display(img_array):
        """Convierte un array NumPy a base64 para ft.Image, manteniendo colores si es posible."""
        if img_array is None:
            return ""
        
        import numpy as np
        from PIL import Image as PILImage
        from io import BytesIO
        import base64

        # Asegurarse de que sea uint8 para PIL
        if img_array.dtype != np.uint8:
            if np.issubdtype(img_array.dtype, np.floating): # Si es flotante (como de img_as_float)
                 img_array_u8 = (np.clip(img_array, 0, 1) * 255).astype(np.uint8)
            else: # Otros tipos numéricos, intentar convertir directamente
                 img_array_u8 = img_array.astype(np.uint8) # Puede fallar o dar malos resultados si no es apropiado
        else:
            img_array_u8 = img_array

        pil_img = PILImage.fromarray(img_array_u8)
        buffered = BytesIO()
        pil_img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    # FilePickers
    async def file_picker1(e):
        files = await ft.FilePicker().pick_files(allow_multiple=False, allowed_extensions=["jpg", "jpeg", "png", "bmp"])
        await on_image_picked(files, 1)
    async def file_picker2(e):
        files = await ft.FilePicker().pick_files(allow_multiple=False, allowed_extensions=["jpg", "jpeg", "png", "bmp"])
        await on_image_picked(files, 2)

    def open_image_in_viewer(e, src_path):
        if src_path and not src_path.startswith("http") and os.path.exists(src_path) and os.path.isfile(src_path):
            if open_file_with_default_program(src_path):
                print(f"Abriendo imagen: {os.path.basename(src_path)}")
            else:
                print(f"No se pudo abrir la imagen: {os.path.basename(src_path)}.")
        elif src_path and src_path.startswith("http"):
            print("No se puede abrir una URL directamente. Debe estar en local.")
        else:
            print("No hay imagen local para mostrar o es un placeholder.")

    def show_alert_dialog(title_text, content):
        dialog = ft.AlertDialog(
            title=ft.Text(title_text),
            content=content if isinstance(content, ft.Control) else ft.Text(content),
            actions=[ft.TextButton("Cerrar", on_click=lambda _: close_dialog(dialog))],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dialog)
        page.update()

    def close_dialog(dialog_instance):
        dialog_instance.open = False
        page.update()

    def show_about_mse_dialog(e):
        mse_content = ft.Column([
            ft.ExpansionTile(
                title=ft.Text("Concepto", weight=ft.FontWeight.BOLD),
                expanded=True,
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("MSE (Mean Squared Error) es un método para medir el error promedio al cuadrado entre dos imágenes. Es una de las métricas más básicas y utilizadas en el procesamiento de señales.")
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("¿Cómo funciona?", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("Calcula la diferencia al cuadrado entre cada píxel correspondiente de las dos imágenes y luego promedia esos valores. Un valor de 0 indica que las imágenes son absolutamente idénticas. Al elevar al cuadrado las diferencias, penaliza más los errores grandes que los pequeños.")
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("Representación Matemática", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Column([
                            ft.Text("Fórmula:", italic=True),
                            ft.Text("MSE = (1 / (M * N)) * Σ Σ [ I1(i, j) - I2(i, j) ]²", font_family="monospace", weight=ft.FontWeight.W_500),
                            ft.Text("\nDonde:", weight=ft.FontWeight.BOLD, size=12),
                            ft.Text("• M, N: Dimensiones de la imagen (ancho y alto).", size=12),
                            ft.Text("• I1(i, j): Valor del píxel en la posición (i, j) de la Imagen 1.", size=12),
                            ft.Text("• I2(i, j): Valor del píxel en la posición (i, j) de la Imagen 2.", size=12),
                            ft.Text("• Σ Σ: Doble sumatoria sobre todas las filas y columnas.", size=12),
                            ft.Text("• [...]²: El cuadrado asegura que las diferencias sean positivas y penaliza errores grandes.", size=12),
                        ])
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("Más información y Referencias", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.LANGUAGE),
                        title=ft.Text("Wikipedia: Mean squared error"),
                        subtitle=ft.Text("Abrir enlace externo"),
                        on_click=lambda _: page.launch_url("https://en.wikipedia.org/wiki/Mean_squared_error")
                    ),
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("Nota: MSE es muy sensible a valores atípicos y no siempre refleja fielmente la percepción visual humana, por lo que suele usarse junto a otras métricas.")
                    )
                ]
            )
        ], tight=True, width=500, scroll=ft.ScrollMode.AUTO)
        
        show_alert_dialog("Sobre MSE (Mean Squared Error)", mse_content)

    def show_about_ssim_dialog(e):
        ssim_content = ft.Column([
            ft.ExpansionTile(
                title=ft.Text("Concepto", weight=ft.FontWeight.BOLD),
                expanded=True,
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("SSIM (Structural Similarity Index) es un método que mide la similitud estructural basándose en la percepción humana, diseñado para superar las limitaciones de métricas como el MSE.")
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("¿Cómo funciona?", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("A diferencia del MSE, el SSIM considera tres factores clave: luminancia, contraste y estructura. El resultado varía entre -1 y 1, donde 1 significa que las imágenes son estructuralmente idénticas.")
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("Representación Matemática", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Column([
                            ft.Text("Fórmula (simplificada):", italic=True),
                            ft.Text("SSIM(x, y) = [ (2μxμy + c1)(2σxy + c2) ] / [ (μx² + μy² + c1)(σx² + σy² + c2) ]", font_family="monospace", weight=ft.FontWeight.W_500),
                            ft.Text("\nDonde:", weight=ft.FontWeight.BOLD, size=12),
                            ft.Text("• μx, μy: Medias (luminancia) de las imágenes x e y.", size=12),
                            ft.Text("• σx², σy²: Varianzas (contraste) de las imágenes x e y.", size=12),
                            ft.Text("• σxy: Covarianza (estructura) entre las imágenes x e y.", size=12),
                            ft.Text("• c1, c2: Constantes para evitar divisiones por cero.", size=12),
                            ft.Text("\nEl índice combina tres comparaciones: Luminancia (l), Contraste (c) y Estructura (s).", size=12, italic=True),
                        ])
                    )
                ]
            ),
            ft.ExpansionTile(
                title=ft.Text("Más información y Referencias", weight=ft.FontWeight.BOLD),
                controls=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.LANGUAGE),
                        title=ft.Text("Wikipedia: Structural similarity"),
                        subtitle=ft.Text("Abrir enlace externo"),
                        on_click=lambda _: page.launch_url("https://en.wikipedia.org/wiki/Structural_similarity")
                    ),
                    ft.Container(
                        padding=ft.Padding.all(10),
                        content=ft.Text("SSIM es el estándar en la industria para evaluar la calidad de imagen y video, ya que se correlaciona mucho mejor con el juicio humano.")
                    )
                ]
            )
        ], tight=True, width=500, scroll=ft.ScrollMode.AUTO)
        
        show_alert_dialog("Sobre SSIM (Structural Similarity Index)", ssim_content)

    def show_about_app_dialog(e):
        about_app_dialog = ft.AlertDialog(
            title=ft.Text(f"Acerca de {APP_TITLE}"),
            content=ft.Column(
                [
                    ft.Row([ft.Image(src="icon.png", width=100, height=100, fit=ft.BoxFit.CONTAIN, border_radius=10),
                    ft.Column([ft.Text(f"Versión: {VERSION_APP}"),
                    ft.Text("Aplicación para comparar imágenes usando varios algoritmos de similitud."),
                    ft.Text("Desarrollado con Flet y Python.")])],wrap=True),
                    ft.Text("\nEsta aplicación permite a los usuarios cargar dos imágenes, seleccionar un algoritmo de comparación (SSIM o MSE), y ver tanto el resultado numérico como una imagen visual de las diferencias entre las dos imágenes cargadas.")
                ], tight=True, spacing=5
            ),
            actions=[ft.TextButton("Cerrar", on_click=lambda _: close_dialog(about_app_dialog))],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(about_app_dialog)
        page.update()

    def show_history_dialog(e):
        # Estado local para el diálogo de historial
        current_history = load_history()
        search_query = ""
        sort_column_index = None
        sort_ascending = True

        def get_filtered_and_sorted_history():
            # 1. Filtrar
            filtered = [
                entry for entry in current_history
                if search_query.lower() in entry["datetime"].lower()
                or search_query.lower() in entry["algorithm"].lower()
                or search_query.lower() in str(entry["result"]).lower()
            ]
            
            # 2. Ordenar
            if sort_column_index is not None:
                cols = ["datetime", "algorithm", "result"]
                if sort_column_index < len(cols):
                    col_name = cols[sort_column_index]
                    # Intentar convertir a float para el resultado si es posible
                    if col_name == "result":
                        filtered.sort(key=lambda x: float(x[col_name]), reverse=not sort_ascending)
                    else:
                        filtered.sort(key=lambda x: x[col_name].lower(), reverse=not sort_ascending)
            
            return filtered

        def restore_comparison(entry):
            try:
                nonlocal history_dialog
                global img1_file_path, img2_file_path, img1_proc_path, img2_proc_path, diff_image_path
                from skimage import io as skimage_io
                
                # 1. Cargar rutas de archivos originales y procesados
                img1_file_path = entry.get("img1")
                img2_file_path = entry.get("img2")
                img1_proc_path = entry.get("img1_proc")
                img2_proc_path = entry.get("img2_proc")
                diff_image_path = entry.get("diff")

                # 2. Cargar imágenes en app_state y UI
                if img1_proc_path and os.path.exists(img1_proc_path):
                    proc1 = skimage_io.imread(img1_proc_path)
                    app_state["img1_processed"] = proc1
                    img_view1.src = numpy_array_to_base64_for_display(proc1)
                    h, w = proc1.shape[:2]
                    img1_dims_text.value = f"Dimensiones: {w}x{h} (Restaurado)"
                
                if img2_proc_path and os.path.exists(img2_proc_path):
                    proc2 = skimage_io.imread(img2_proc_path)
                    app_state["img2_processed"] = proc2
                    img_view2.src = numpy_array_to_base64_for_display(proc2)
                    h, w = proc2.shape[:2]
                    img2_dims_text.value = f"Dimensiones: {w}x{h} (Restaurado)"
                
                if diff_image_path and os.path.exists(diff_image_path):
                    diff_img = skimage_io.imread(diff_image_path)
                    diff_img_view.src = numpy_array_to_base64_for_display(diff_img)
                
                # 3. Restaurar algoritmo y resultado
                algo_dropdown.value = entry.get("algorithm", DEFAULT_ALGORITHM)
                result_text.value = entry.get("result", "")
                
                show_status(f"Comparación del {entry['datetime']} restaurada.", ft.Colors.GREEN)
                close_dialog(history_dialog)
                page.update()
            except Exception as ex:
                show_status(f"Error al restaurar: {ex}", ft.Colors.RED)

        def refresh_history_table():
            display_history = get_filtered_and_sorted_history()
            rows = []
            for entry in display_history:
                rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(entry["datetime"])),
                            ft.DataCell(ft.Text(entry["algorithm"])),
                            ft.DataCell(ft.Text(entry["result"])),
                            ft.DataCell(
                                ft.Row(
                                    [
                                        ft.IconButton(ft.Icons.RESTORE, tooltip="Restaurar", on_click=lambda e, ent=entry: restore_comparison(ent)),
                                        ft.IconButton(ft.Icons.IMAGE_OUTLINED, tooltip="Imagen 1", on_click=lambda e, path=entry["img1"]: open_image_in_viewer(e, path)),
                                        ft.IconButton(ft.Icons.IMAGE_OUTLINED, tooltip="Imagen 2", on_click=lambda e, path=entry["img2"]: open_image_in_viewer(e, path)),
                                        ft.IconButton(ft.Icons.DIFFERENCE, tooltip="Diferencias", on_click=lambda e, path=entry["diff"]: open_image_in_viewer(e, path)),
                                        ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.RED, tooltip="Eliminar", on_click=lambda e, ent=entry: delete_entry(ent)),
                                    ],
                                    spacing=0,
                                )
                            ),
                        ]
                    )
                )
            history_table.rows = rows
            page.update()

        def delete_entry(entry_to_delete):
            if entry_to_delete in current_history:
                current_history.remove(entry_to_delete)
                save_history(current_history)
                refresh_history_table()

        def on_search_change(e):
            nonlocal search_query
            search_query = e.control.value
            refresh_history_table()

        def on_sort(e):
            nonlocal sort_column_index, sort_ascending
            sort_column_index = e.column_index
            sort_ascending = e.ascending
            history_table.sort_column_index = sort_column_index
            history_table.sort_ascending = sort_ascending
            refresh_history_table()

        async def export_csv(e):
            data = get_filtered_and_sorted_history()
            if not data:
                show_status("No hay datos para exportar.", ft.Colors.ORANGE)
                return
            
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["Fecha y Hora", "Algoritmo", "Resultado", "Ruta Imagen 1", "Ruta Imagen 2", "Ruta Diferencias"])
            for entry in data:
                writer.writerow([
                    entry.get("datetime", ""),
                    entry.get("algorithm", ""),
                    entry.get("result", ""),
                    entry.get("img1", ""),
                    entry.get("img2", ""),
                    entry.get("diff", "")
                ])
            
            await ft.Clipboard().set(output.getvalue())
            show_status("Historial exportado como CSV al portapapeles.", ft.Colors.GREEN)

        async def export_markdown(e):
            data = get_filtered_and_sorted_history()
            if not data:
                show_status("No hay datos para exportar.", ft.Colors.ORANGE)
                return
            
            md_content = "| Fecha y Hora | Algoritmo | Resultado |\n"
            md_content += "| --- | --- | --- |\n"
            for entry in data:
                md_content += f"| {entry.get('datetime', '')} | {entry.get('algorithm', '')} | {entry.get('result', '')} |\n"
            
            await ft.Clipboard().set(md_content)
            show_status("Historial exportado como Markdown al portapapeles.", ft.Colors.GREEN)

        search_field = ft.TextField(
            label="Buscar por fecha, algoritmo o resultado...",
            prefix_icon=ft.Icons.SEARCH,
            on_change=on_search_change,
            expand=True
        )

        export_buttons = ft.Row(
            [
                ft.Button("Exportar CSV", icon=ft.Icons.DESCRIPTION, on_click=export_csv),
                ft.Button("Exportar Markdown", icon=ft.Icons.TABLE_CHART, on_click=export_markdown),
            ],
            alignment=ft.MainAxisAlignment.START,
        )

        history_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Fecha y Hora"), on_sort=on_sort),
                ft.DataColumn(ft.Text("Algoritmo"), on_sort=on_sort),
                ft.DataColumn(ft.Text("Resultado"), on_sort=on_sort, numeric=True),
                ft.DataColumn(ft.Text("Acciones")),
            ],
            rows=[],
        )

        history_dialog = ft.AlertDialog(
            title=ft.Text("Historial de Comparaciones"),
            content=ft.Column(
                [
                    ft.Row([search_field]),
                    export_buttons,
                    ft.Divider(),
                    history_table
                ],
                scroll=ft.ScrollMode.AUTO,
                tight=True,
                width=800
            ),
            actions=[ft.TextButton("Cerrar", on_click=lambda _: close_dialog(history_dialog))],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        
        page.show_dialog(history_dialog)
        refresh_history_table()

    def toggle_theme(e):
        """Cambia entre tema claro y oscuro."""
        nonlocal current_theme
        if current_theme == ft.ThemeMode.LIGHT:
            current_theme = ft.ThemeMode.DARK
        else:
            current_theme = ft.ThemeMode.LIGHT
        
        page.theme_mode = current_theme
        save_theme_preference(current_theme)
        page.update()
        show_status(f"Tema cambiado a {'Oscuro' if current_theme == ft.ThemeMode.DARK else 'Claro'}", ft.Colors.GREEN)

    app_bar = ft.AppBar(
            title=ft.Text(f"{APP_TITLE}", size=24, weight=ft.FontWeight.BOLD),
            center_title=False,
            bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.SURFACE),
            actions=[
                ft.PopupMenuButton(
                    items=[
                        ft.PopupMenuItem(
                            content=ft.Row([
                                ft.Icon(ft.Icons.BRIGHTNESS_4),
                                ft.Text("Tema Oscuro/Claro")
                            ]),
                            on_click=toggle_theme
                        ),
                        ft.PopupMenuItem(content=ft.Text("Historial"), on_click=show_history_dialog),
                        ft.PopupMenuItem(content=ft.Text("Sobre SSIM"), on_click=show_about_ssim_dialog),
                        ft.PopupMenuItem(content=ft.Text("Sobre MSE"), on_click=show_about_mse_dialog),
                        ft.PopupMenuItem(content=ft.Text("Acerca de..."), on_click=show_about_app_dialog)
                    ]
                )
            ]
        )
    page.appbar = app_bar

    # Vistas de Imagen
    global img1_file_path, img2_file_path
    img_view1 = ft.Image(src=PLACEHOLDER_IMG_A_COLOR, width=IMAGE_WIDTH, fit=ft.BoxFit.CONTAIN)
    img1_dims_text = ft.Text("", size=12, italic=True)
    img_view1_clickable = ft.GestureDetector(content=img_view1, on_tap=lambda e: open_image_in_viewer(e, img1_file_path))
    
    img_view2 = ft.Image(src=PLACEHOLDER_IMG_B_COLOR, width=IMAGE_WIDTH, fit=ft.BoxFit.CONTAIN)
    img2_dims_text = ft.Text("", size=12, italic=True)
    img_view2_clickable = ft.GestureDetector(content=img_view2, on_tap=lambda e: open_image_in_viewer(e, img2_file_path))
    diff_img_view = ft.Image(src=PLACEHOLDER_PENDING, fit=ft.BoxFit.CONTAIN)
    diff_img_view_clickable = ft.GestureDetector(content=diff_img_view, on_tap=lambda e: open_image_in_viewer(e, diff_image_path))

    # Controles
    btn_pick1 = ft.Button("Seleccionar Imagen 1", icon=ft.Icons.UPLOAD_FILE, on_click=file_picker1)
    btn_pick2 = ft.Button("Seleccionar Imagen 2", icon=ft.Icons.UPLOAD_FILE, on_click=file_picker2)
    
    algo_dropdown = ft.Dropdown(
        label="Algoritmo de Comparación",
        options=[ft.dropdown.Option(key) for key in ALGORITHMS_MAP.keys()],
        value=DEFAULT_ALGORITHM,
        width=200
    )

    result_text = ft.TextField(label="Resultado", read_only=True, multiline=False, expand=True)

    def compare_images_action(e):
        img1_proc = app_state["img1_processed"]
        img2_proc = app_state["img2_processed"]
        if img1_proc is None or img2_proc is None:
            print("Estado actual del app_state:", app_state)
            show_status("Por favor, carga ambas imágenes antes de comparar.", ft.Colors.RED)
            return
        
        all_adjustments = []

        # 1. Ajustar canales primero para que el redimensionamiento sea consistente si es necesario
        img1_matched, img2_matched, chan_adj = match_channels(img1_proc, img2_proc)
        all_adjustments.extend(chan_adj)

        # 2. Redimensionar la imagen 2 para que coincida con la imagen 1 SI ES NECESARIO (H x W)
        if img1_matched.shape[:2] != img2_matched.shape[:2]:
            all_adjustments.append(f"Imagen 2 redimensionada de {img2_matched.shape[:2]} a {img1_matched.shape[:2]}")
            img2_final = resize_image_if_needed(img2_matched, img1_matched.shape)
            img1_final = img1_matched
        else:
            img1_final = img1_matched
            img2_final = img2_matched

        # Notificar ajustes
        if all_adjustments:
            show_status(f"Ajustes: {'. '.join(all_adjustments)}.", ft.Colors.AMBER)

        selected_algorithm = algo_dropdown.value
        score_val, score_msg = calculate_similarity(img1_final, img2_final, selected_algorithm)

        if score_val is not None:
            result_text.value = score_val
            # Combinar mensaje de score con ajustes si existen
            final_status = f"{score_msg}. {' (Se aplicaron ajustes automáticos)' if all_adjustments else ''}"
            show_status(final_status, ft.Colors.GREEN)
            
            # Definir el path de salida para la imagen de diferencias en el directorio de la app
            img2_name = os.path.splitext(os.path.basename(img2_file_path))[0] if img2_file_path else "untitled"
            diff_output_path = os.path.join(APP_FILES_DIR, f"diff_{img2_name}.png")

            # Generar y mostrar imagen de diferencias
            diff_b64, saved_path = generate_diff_image_display(img1_final, img2_final, diff_output_path)
            
            global diff_image_path
            diff_image_path = saved_path

            if diff_b64:
                diff_img_view.src = diff_b64
                # Registrar en el historial
                add_to_history(selected_algorithm, score_val, img1_file_path, img2_file_path, diff_image_path, img1_proc_path, img2_proc_path)
            else:
                diff_img_view.src = PLACEHOLDER_PENDING # Limpiar si falla
                show_status(f"{score_msg}. No se pudo generar imagen de diferencias.", ft.Colors.ORANGE)
        else:
            result_text.value = ""
            diff_img_view.src = PLACEHOLDER_PENDING
            show_status(score_msg, ft.Colors.RED) # score_msg ya contiene el error
        page.update()

    compare_button = ft.Button("Comparar Imágenes", icon=ft.Icons.COMPARE, on_click=compare_images_action)

    async def copy_result_action(e):
        if result_text.value:
            await ft.Clipboard().set(result_text.value)
            show_status(f"Resultado '{result_text.value}' copiado al portapapeles.", ft.Colors.BLUE)
        else:
            show_status("No hay resultado para copiar.", ft.Colors.ORANGE)

    copy_button = ft.IconButton(ft.Icons.COPY, tooltip="Copiar resultado", on_click=copy_result_action)

    # --- Layout de la Página ---
    page.add(
        ft.Column(
            [
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Column([
                                    btn_pick1,
                                    ft.Text("Imagen 1", weight=ft.FontWeight.BOLD),
                                    img_view1_clickable,
                                    img1_dims_text
                                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                                ft.Column([
                                    btn_pick2,
                                    ft.Text("Imagen 2", weight=ft.FontWeight.BOLD),
                                    img_view2_clickable,
                                    img2_dims_text
                                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_AROUND,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            wrap=True
                        ),
                        ft.Divider(),
                        ft.Row(
                            [algo_dropdown, compare_button],
                            alignment=ft.MainAxisAlignment.CENTER,
                            wrap=True
                        ),
                        ft.Row(
                            [result_text, copy_button],
                            alignment=ft.MainAxisAlignment.CENTER
                        ),
                        ft.Divider(),
                        ft.Text("Imagen de Diferencias", size=18, weight=ft.FontWeight.BOLD),
                        ft.Container(content=diff_img_view_clickable, alignment=ft.Alignment.CENTER),
                        ft.Button(
                            "Abrir carpeta de salida",
                            icon=ft.Icons.FOLDER_OPEN,
                            on_click=lambda _: open_file_with_default_program(APP_FILES_DIR)
                        ),
                        ],
                        alignment=ft.MainAxisAlignment.START,                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=15,
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                ),
                ft.Container(
                    content=status_text,
                    padding=ft.Padding.symmetric(horizontal=15, vertical=5),
                    bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.SURFACE),
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
            ],
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
            expand=True,
        )
    )

if __name__ == "__main__":
    ft.run(main)