# --- 1. Control de advertencias y logs ---
import warnings
warnings.filterwarnings("ignore")  # Oculta advertencias para mantener limpia la salida del notebook

import logging
logger = logging.getLogger()
logger.setLevel(logging.CRITICAL)  # Solo muestra logs críticos y evita mensajes informativos/de aviso

# --- 2. Librerías estándar, visualización y clientes ---
import json
from IPython.display import JSON  # Visor interactivo de JSON dentro de Jupyter/IPython

from unstructured_client import UnstructuredClient
from unstructured_client.models import shared
from unstructured_client.models.errors import SDKError

# Funciones para chunking (agrupar elementos en fragmentos) y reconstruir objetos Element desde dicts
from unstructured.chunking.basic import chunk_elements
from unstructured.chunking.title import chunk_by_title
from unstructured.staging.base import dict_to_elements

import chromadb  # Base de datos vectorial usada para indexar textos, metadatos y buscar

from Utils import Utils
utils = Utils()

# Obtiene credenciales y URL configuradas para el entorno del curso
DLAI_API_KEY = utils.get_dlai_api_key()
DLAI_API_URL = utils.get_dlai_url()

# Inicializa el cliente de la API de Unstructured
s = UnstructuredClient(
    api_key_auth=DLAI_API_KEY,
    server_url=DLAI_API_URL,
)

# --- 3. Visualización de referencia y particionado del archivo EPUB ---
from IPython.display import Image
Image(filename="images/winter-sports-cover.png", height=400, width=400)  # Muestra portada de referencia
Image(filename="images/winter-sports-toc.png", height=400, width=400)    # Muestra tabla de contenido de referencia

# Ruta del archivo EPUB a procesar (nota: aquí está escrita como 'ilename', verificar si más abajo se usa 'filename')
ilename = "example_files/winter-sports.epub"

# Lee el archivo en modo binario y lo empaqueta para enviarlo a la API
with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

# Configura los parámetros de particionado
req = shared.PartitionParameters(files=files)

# Envía la petición a la API y captura errores del SDK si ocurren
try:
    resp = s.general.partition(req)
except SDKError as e:
    print(e)

# Muestra los primeros 3 elementos extraídos en formato JSON
JSON(json.dumps(resp.elements[0:3], indent=2))

# --- 4. Búsqueda de títulos y mapeo de capítulos por ID ---
# Filtra los elementos de tipo 'Title' que contienen "hockey" (insensible a mayúsculas/minúsculas)
[x for x in resp.elements if x["type"] == "Title" and "hockey" in x["text"].lower()]

# Lista de nombres de capítulos/secciones de interés
chapters = [
    "THE SUN-SEEKER",
    "RINKS AND SKATERS",
    "TEES AND CRAMPITS",
    "ICE-HOCKEY",
    "SKI-ING",
    "NOTES ON WINTER RESORTS",
    "FOR PARENTS AND GUARDIANS",
]

# Construye un diccionario {element_id: nombre_capitulo} para cada título que coincida con `chapters`
chapter_ids = {}
for element in resp.elements:
    for chapter in chapters:
        if chapter in element["text"] and element["type"] == "Title":
            chapter_ids[element["element_id"]] = chapter
            break

chapter_ids  # Inspecciona el mapeo generado

# Invierte el diccionario ({nombre_capitulo: element_id}) y busca el primer elemento
# cuyo `parent_id` apunte al título "ICE-HOCKEY" (contenido hijo de esa sección)
chapter_to_id = {v: k for k, v in chapter_ids.items()}
[x for x in resp.elements if x["metadata"].get("parent_id") == chapter_to_id["ICE-HOCKEY"]][0]

# --- 5. Carga a base de datos vectorial (ChromaDB) ---
# Crea un cliente persistente en la carpeta "chroma_tmp" permitiendo reinicios y limpia la BD
client = chromadb.PersistentClient(path="chroma_tmp", settings=chromadb.Settings(allow_reset=True))
client.reset()

# Crea (o recrea) una colección configurada para medir similitud por coseno
collection = client.create_collection(
    name="winter_sports",
    metadata={"hnsw:space": "cosine"}
)

# Inserta cada elemento extraído junto con su ID y el metadato de capítulo resuelto desde `parent_id`
for element in resp.elements:
    parent_id = element["metadata"].get("parent_id")
    chapter = chapter_ids.get(parent_id, "")  # Si no tiene capítulo mapeado, asigna cadena vacía
    collection.add(
        documents=[element["text"]],
        ids=[element["element_id"]],
        metadatas=[{"chapter": chapter}]
    )

# --- 6. Inspección y búsqueda híbrida (similitud semántica + filtro por metadatos) ---
# Muestra una muestra de documentos cargados en la colección
results = collection.peek()
print(results["documents"])

# Busca los 2 textos más similares a la pregunta, pero restringiendo los resultados al capítulo "ICE-HOCKEY"
result = collection.query(
    query_texts=["How many players are on a team?"],
    n_results=2,
    where={"chapter": "ICE-HOCKEY"},
)
print(json.dumps(result, indent=2))

# --- 7. Chunking basado en títulos ---
# Convierte la lista de diccionarios (`resp.elements`) en objetos Element de unstructured
elements = dict_to_elements(resp.elements)

# Agrupa elementos respetando títulos como puntos de corte, fusionando textos cortos (< 100 chars)
# y limitando cada chunk a un máximo de 3000 caracteres
chunks = chunk_by_title(
    elements,
    combine_text_under_n_chars=100,
    max_characters=3000,
)

# Muestra el primer chunk serializado a diccionario/JSON
JSON(json.dumps(chunks[0].to_dict(), indent=2))

len(elements)  # Cantidad total de elementos atómicos originales
len(chunks)    # Cantidad total de chunks resultantes tras agrupar

# --- 8. Widget para subir archivos propios y listar carpeta de ejemplos ---
import panel as pn
from Utils import upld_file
pn.extension()

upld_widget = upld_file()
pn.Row(upld_widget.widget_file_upload)  # Renderiza el selector para subir archivos al entorno

!ls ./example_files  # Comando de shell (en notebook) para listar archivos disponibles en ./example_files