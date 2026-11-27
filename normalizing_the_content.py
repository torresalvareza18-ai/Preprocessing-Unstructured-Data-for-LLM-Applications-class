# Warning control
import warnings
warnings.filterwarnings('ignore')

# Permiten serializar estrucxturas de python a json y renderizarelas de foram interactiva
# legible dentro de Jyupiter
from IPython.display import JSON
import json

# Instancia el cliente apuntando a la URL y API keyh configurados para el entorno
from unstructured_client import UnstructuredClient
from unstructured_client.models import shared
from unstructured_client.models.errors import SDKError


# Funciones locales de la libreria open-source unstructures que parsean HTML y PPTX usando 
# reglas basadas en eestructura/XML sin necesitar un modelo pesado en GPU ni llamada remota
from unstructured.partition.html import partition_html
from unstructured.partition.pptx import partition_pptx

from Utils import Utils
utils = Utils()

DLAI_API_KEY = utils.get_dlai_api_key()
DLAI_API_URL = utils.get_dlai_url()

s = UnstructuredClient(
    api_key_auth=DLAI_API_KEY,
    server_url=DLAI_API_URL,
)

# Example Document: Medium Blog HTML Page

from IPython.display import Image
Image(filename="images/HTML_demo.png", height=600, width=600)

filename = "example_files/medium_blog.html"
# Devuelve una lsita de objetos ELement de unstructured, cada uno con tipo de elemento, texto
# y metadatos
elements = partition_html(filename=filename)

element_dict = [el.to_dict() for el in elements]
example_output = json.dumps(element_dict[11:15], indent=2)
print(example_output)

JSON(example_output)

# Example Doc: MSFT PowerPoint on OpenAI

Image(filename="images/pptx_slide.png", height=600, width=600) 

filename = "example_files/msft_openai.pptx"
# Lee el XML interno del pptx y serializando todos los elementos [:] directo a JSON
elements = partition_pptx(filename=filename)

element_dict = [el.to_dict() for el in elements]
JSON(json.dumps(element_dict[:], indent=2))

# Example Document: PDF on Chain-of-Thought

Image(filename="images/cot_paper.png", height=600, width=600) 

# Abre el pdf en modo binario("rb") y lo envuelve en shared.Files para enviarlo en 
# la peticion
filename = "example_files/CoT.pdf"
with open(filename, "rb") as f:
    files=shared.Files(
        content=f.read(), 
        file_name=filename,
    )

#Define como procesar el PDF
req = shared.PartitionParameters(
    files=files,
    # Usa modelos de vision de alta resolucion para detectar regiones visuales como
    # (titulos, parrafos, tablas, imagenes) en lugar de solo extraer texto plano por
    # coordenadas simples
    strategy='hi_res',
    # Indica  al pipeline que reconozca y estructure la oirganizacion interna de las
    # tablas dentro del PDF
    pdf_infer_table_structure=True,
    languages=["eng"],
)
try:
    # Envia el trabajo al api
    resp = s.general.partition(req)
    # Viene como lista de diccionario/obnjetos serilizables, lista para inspeccionarse
    # o guardarse en disco/pipeline
    print(json.dumps(resp.elements[:3], indent=2))
except SDKError as e:
    print(e)
    
JSON(json.dumps(resp.elements, indent=2))

# Work With Your Own Files

import panel as pn
#import param
from Utils import upld_file
pn.extension()

upld_widget = upld_file()
pn.Row(upld_widget.widget_file_upload)