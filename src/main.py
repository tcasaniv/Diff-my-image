import flet as ft
from skimage import io as skimage_io, img_as_float, color, transform
from skimage.metrics import structural_similarity as ssim_metric
from skimage.metrics import mean_squared_error as mse_metric
import numpy as np
import base64
from io import BytesIO
from PIL import Image as PILImage
import matplotlib
matplotlib.use('Agg') # Backend no interactivo para matplotlib en Flet
import matplotlib.pyplot as plt
import os
import platform
import subprocess

# --- Constantes y Configuración ---
APP_TITLE = "Diff my image | Comparador de Imágenes"
DEFAULT_ALGORITHM = "SSIM"
ALGORITHMS_MAP = {
    "SSIM": ssim_metric,
    "MSE": mse_metric
}
IMAGE_WIDTH = 300
IMAGE_HEIGHT = 300

# PLACEHOLDER_IMG_A_COLOR = "https://fakeimg.pl/600x400/1e88e5/ffffff?text=Imagen+A+Original&font=noto&font_size=30"
PLACEHOLDER_IMG_A_COLOR = "PLACEHOLDER_IMG_A_COLOR.png"
# PLACEHOLDER_IMG_B_COLOR = "https://fakeimg.pl/600x400/43a047/ffffff?text=Imagen+B+Original&font=noto&font_size=30"
PLACEHOLDER_IMG_B_COLOR = "PLACEHOLDER_IMG_B_COLOR.png"
# PLACEHOLDER_PENDING = "https://fakeimg.pl/600x400/757575/ffffff?text=Imagen+de+diferencias+pendiente&font=noto&font_size=30"
PLACEHOLDER_PENDING = "PLACEHOLDER_PENDING.png"

img1_file_path = None
img2_file_path = None
diff_image_path = None

# --- Funciones de Lógica de Imagen ---

def preprocess_image(image_array):
    """Convierte la imagen a escala de grises y float."""
    if image_array is None:
        return None
    img = img_as_float(image_array)

    if img.ndim == 3: # Si la imagen tiene canales (es a color o con transparencia)
        # Si tiene 4 canales (RGBA), la convertimos a RGB primero.
        # Esto elimina el canal de transparencia.
        if img.shape[2] == 4:
            img = color.rgba2rgb(img)
        
        # Ahora, si la imagen es RGB (3 canales), la convertimos a escala de grises.
        # Esta condición se cumple si la imagen original era RGB o si la acabamos de convertir de RGBA.
        if img.shape[2] == 3:
            img = color.rgb2gray(img)
            
    # Si la imagen ya era 2D (escala de grises), no se hace nada y se retorna directamente.
    return img

def resize_image_if_needed(img_to_resize, reference_img_shape):
    """Redimensiona img_to_resize a reference_img_shape si no coinciden."""
    if img_to_resize.shape != reference_img_shape:
        return transform.resize(img_to_resize, reference_img_shape, anti_aliasing=True)
    return img_to_resize

def calculate_similarity(img1_processed, img2_processed, algorithm_name):
    """Calcula la similitud/diferencia usando el algoritmo especificado."""
    if img1_processed is None or img2_processed is None:
        return None, "Error: Una o ambas imágenes no están cargadas."

    algo_func = ALGORITHMS_MAP.get(algorithm_name)
    if not algo_func:
        return None, f"Error: Algoritmo '{algorithm_name}' no reconocido."

    try:
        if algorithm_name == "SSIM":
            # Para SSIM, el data_range es importante. Nuestras imágenes son float [0,1]
            score = algo_func(img1_processed, img2_processed, data_range=1.0)
            # SSIM: más alto es más similar (0 a 1)
            return f"{score:.4f}", f"Índice de Similitud Estructural (SSIM): {score:.4f}"
        elif algorithm_name == "MSE":
            score = algo_func(img1_processed, img2_processed)
            # MSE: más bajo es más similar (0 es idéntico)
            return f"{score:.4f}", f"Error Cuadrático Medio (MSE): {score:.4f}"
    except ValueError as e:
        return None, f"Error al calcular: {e}. Asegúrate de que las imágenes tengan dimensiones compatibles."
    return None, "Error desconocido durante el cálculo."

def generate_diff_image_display(img1_processed, img2_processed, output_path=None):
    """Genera una imagen de diferencias visuales, la guarda y devuelve como base64 y su path."""
    if img1_processed is None or img2_processed is None:
        return None, None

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
            if not os.path.exists(directory):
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

# --- Componentes de UI y Lógica de Flet ---

def main(page: ft.Page):
    page.title = APP_TITLE
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.theme_mode = ft.ThemeMode.LIGHT # O DARK

    # Almacenamiento de datos de imagen (NumPy arrays originales)
    img1_data_raw = ft.Ref[np.ndarray]()
    img2_data_raw = ft.Ref[np.ndarray]()
    
    # Almacenamiento de datos de imagen (NumPy arrays preprocesados para comparación)
    img1_data_processed = ft.Ref[np.ndarray]()
    img2_data_processed = ft.Ref[np.ndarray]()


    def show_status(message, color=ft.Colors.BLACK):
        status_text.value = message
        status_text.color = color
        page.update()

    def on_image_picked(e: ft.FilePickerResultEvent, img_slot: int):
        if e.files:
            file_path = e.files[0].path
            try:
                global img1_file_path, img2_file_path
                img_array = skimage_io.imread(file_path)
                if img_slot == 1:
                    img1_file_path = file_path
                    img1_data_raw.current = img_array
                    img_view1.src_base64 = numpy_array_to_base64_for_display(img_array)
                    img1_data_processed.current = preprocess_image(img_array)
                    show_status("Imagen 1 cargada.", ft.Colors.GREEN)
                elif img_slot == 2:
                    img2_file_path = file_path
                    img2_data_raw.current = img_array
                    img_view2.src_base64 = numpy_array_to_base64_for_display(img_array)
                    # Preprocesar la imagen 2. No la redimensionamos aún.
                    img2_data_processed.current = preprocess_image(img_array)
                    show_status("Imagen 2 cargada.", ft.Colors.GREEN)
                
                # Limpiar resultados anteriores si se carga una nueva imagen
                result_text.value = ""
                diff_img_view.src_base64 = ""

            except Exception as ex:
                show_status(f"Error al cargar imagen {img_slot}: {ex}", ft.Colors.RED)
        else:
            show_status(f"No se seleccionó archivo para imagen {img_slot}.", ft.Colors.ORANGE)
        page.update()

    def numpy_array_to_base64_for_display(img_array):
        """Convierte un array NumPy a base64 para ft.Image, manteniendo colores si es posible."""
        if img_array is None:
            return ""
        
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
    file_picker1 = ft.FilePicker(on_result=lambda e: on_image_picked(e, 1))
    file_picker2 = ft.FilePicker(on_result=lambda e: on_image_picked(e, 2))
    page.overlay.extend([file_picker1, file_picker2]) # Necesario para FilePicker

    def open_image_in_viewer(e, src_path: str):
        if src_path and not src_path.startswith("http") and os.path.exists(src_path) and os.path.isfile(src_path):
            if open_file_with_default_program(src_path):
                print(f"Abriendo imagen: {os.path.basename(src_path)}")
            else:
                print(f"No se pudo abrir la imagen: {os.path.basename(src_path)}.")
        elif src_path and src_path.startswith("http"):
            print("No se puede abrir una URL directamente. Debe estar en local.")
        else:
            print("No hay imagen local para mostrar o es un placeholder.")

    # Vistas de Imagen
    global img1_file_path, img2_file_path
    img_view1 = ft.Image(src=PLACEHOLDER_IMG_A_COLOR, width=IMAGE_WIDTH, fit=ft.ImageFit.CONTAIN)
    img_view1_clickable = ft.GestureDetector(content=img_view1, on_tap=lambda e: open_image_in_viewer(e, img1_file_path))
    img_view2 = ft.Image(src=PLACEHOLDER_IMG_B_COLOR, width=IMAGE_WIDTH, fit=ft.ImageFit.CONTAIN)
    img_view2_clickable = ft.GestureDetector(content=img_view2, on_tap=lambda e: open_image_in_viewer(e, img2_file_path))
    diff_img_view = ft.Image(src=PLACEHOLDER_PENDING, fit=ft.ImageFit.CONTAIN)
    diff_img_view_clickable = ft.GestureDetector(content=diff_img_view, on_tap=lambda e: open_image_in_viewer(e, diff_image_path))

    # Controles
    btn_pick1 = ft.ElevatedButton("Seleccionar Imagen 1", icon=ft.Icons.UPLOAD_FILE, on_click=lambda _: file_picker1.pick_files(allow_multiple=False, allowed_extensions=["jpg", "jpeg", "png", "bmp", "gif"]))
    btn_pick2 = ft.ElevatedButton("Seleccionar Imagen 2", icon=ft.Icons.UPLOAD_FILE, on_click=lambda _: file_picker2.pick_files(allow_multiple=False, allowed_extensions=["jpg", "jpeg", "png", "bmp", "gif"]))
    
    algo_dropdown = ft.Dropdown(
        label="Algoritmo de Comparación",
        options=[ft.dropdown.Option(key) for key in ALGORITHMS_MAP.keys()],
        value=DEFAULT_ALGORITHM,
        width=200
    )

    result_text = ft.TextField(label="Resultado", read_only=True, multiline=False, expand=True)
    status_text = ft.Text("")

    def compare_images_action(e):
        if img1_data_processed.current is None or img2_data_processed.current is None:
            show_status("Por favor, carga ambas imágenes antes de comparar.", ft.Colors.RED)
            result_text.value = ""
            diff_img_view.src_base64 = ""
            page.update()
            return

        img1_proc = img1_data_processed.current
        img2_proc = img2_data_processed.current # Aún no redimensionada
        
        # Redimensionar la imagen 2 para que coincida con la imagen 1 SI ES NECESARIO
        # Esto es importante para la mayoría de los algoritmos de comparación.
        if img1_proc.shape != img2_proc.shape:
            show_status(f"Las imágenes tienen tamaños diferentes. Redimensionando la Imagen 2 ({img2_proc.shape}) para que coincida con la Imagen 1 ({img1_proc.shape}).", ft.Colors.AMBER)
            img2_proc_resized = resize_image_if_needed(img2_proc, img1_proc.shape)
            if img2_proc_resized is None: # Fallo en el redimensionamiento
                show_status("Error al redimensionar la imagen 2.", ft.Colors.RED)
                return
        else:
            img2_proc_resized = img2_proc # No necesita redimensionar

        selected_algorithm = algo_dropdown.value
        score_val, score_msg = calculate_similarity(img1_proc, img2_proc_resized, selected_algorithm)

        if score_val is not None:
            result_text.value = score_val
            show_status(score_msg, ft.Colors.GREEN)
            
            # Definir el path de salida para la imagen de diferencias
            output_dir = os.path.dirname(img2_file_path) if img2_file_path else "."
            img2_name = os.path.splitext(os.path.basename(img2_file_path))[0] if img2_file_path else "untitled"
            diff_output_path = os.path.join(output_dir, f"diff_{img2_name}.png")

            # Generar y mostrar imagen de diferencias
            diff_b64, saved_path = generate_diff_image_display(img1_proc, img2_proc_resized, diff_output_path)
            
            global diff_image_path
            diff_image_path = saved_path

            if diff_b64:
                diff_img_view.src_base64 = diff_b64
            else:
                diff_img_view.src_base64 = "" # Limpiar si falla
                show_status(f"{score_msg}. No se pudo generar imagen de diferencias.", ft.Colors.ORANGE)
        else:
            result_text.value = ""
            diff_img_view.src_base64 = ""
            show_status(score_msg, ft.Colors.RED) # score_msg ya contiene el error
        page.update()

    compare_button = ft.ElevatedButton("Comparar Imágenes", icon=ft.Icons.COMPARE, on_click=compare_images_action)

    def copy_result_action(e):
        if result_text.value:
            page.set_clipboard(result_text.value)
            show_status(f"Resultado '{result_text.value}' copiado al portapapeles.", ft.Colors.BLUE)
        else:
            show_status("No hay resultado para copiar.", ft.Colors.ORANGE)

    copy_button = ft.IconButton(ft.Icons.COPY, tooltip="Copiar resultado", on_click=copy_result_action)

    # --- Layout de la Página ---
    page.add(
        ft.Column(
            [
                ft.Text(APP_TITLE, size=24, weight=ft.FontWeight.BOLD),
                ft.Row(
                    [
                        ft.Column([
                            btn_pick1,
                            ft.Text("Imagen 1", weight=ft.FontWeight.BOLD),
                            img_view1_clickable
                            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                        ft.Column([
                            btn_pick2,
                            ft.Text("Imagen 2", weight=ft.FontWeight.BOLD),
                            img_view2_clickable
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
                ft.Container(content=diff_img_view_clickable, alignment=ft.alignment.center),
                status_text,
            ],
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=15,
            scroll=ft.ScrollMode.AUTO # Para que sea scrollable si el contenido es muy largo
        )
    )
    page.scroll = "always"
    page.update()

if __name__ == "__main__":
    ft.app(target=main)