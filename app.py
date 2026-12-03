import os
import base64
from pathlib import Path
import requests
import streamlit as st
from PIL import Image
from whatsapp_contact import request_summary, whatsapp_url

LOGO = Path(__file__).parent / 'logo_abril.webp'
st.set_page_config(page_title='Abril Ideas Creativas', page_icon=Image.open(LOGO))
st.markdown(
    '<style>.stMainBlockContainer{padding-top:2rem;}'
    '.abril-header{width:240px;max-width:100%;height:174px;overflow:hidden;}'
    '.abril-header img{width:240px!important;max-width:100%;height:auto;'
    'display:block;transform:translateY(-28px);}</style>',
    unsafe_allow_html=True,
)
logo_data = base64.b64encode(LOGO.read_bytes()).decode('ascii')
st.markdown(
    '<div class="abril-header">'
    f'<img src="data:image/webp;base64,{logo_data}" alt="Abril Ideas Creativas"></div>',
    unsafe_allow_html=True,
)
st.caption('Prototipo académico de orientación para impresión 3D')
@st.cache_resource
def internal_backend():
    from backend_runtime import start_backend
    return start_backend()

# Sin URL externa inicia una API Flask WSGI interna en el mismo contenedor.
# Así la app publicada no depende de mantener abierta una sesión de Colab.
try:
    external = os.environ.get('API_URL') or st.secrets.get('API_URL', '')
except st.errors.StreamlitSecretNotFoundError:
    external = ''
if external:
    api = external.rstrip('/')
    try:
        key = os.environ.get('API_KEY') or st.secrets.get('API_KEY', '')
    except st.errors.StreamlitSecretNotFoundError:
        key = ''
else:
    api, key = internal_backend()
headers = {'X-API-Key': key} if key else {}
st.session_state.setdefault('estado', {})
st.session_state.setdefault('mensajes', [])
st.info('No ingreses nombres, domicilios ni datos de pago. Aquí preparas tu solicitud; para hacerla llegar a Abril, continúa por WhatsApp y pulsa Enviar. Abril debe confirmar la cotización.')
with st.expander('Demostración académica de reconocimiento de imágenes (opcional)'):
    st.caption('Esta prueba no es necesaria para cotizar. Las imágenes de esta sección no se adjuntan ni se envían a Abril. Si tienes una muestra, puedes adjuntarla directamente en WhatsApp.')
    image = st.file_uploader('JPG, PNG o WEBP hasta 5 MB', type=['jpg','jpeg','png','webp'])
    if image is not None:
        st.image(image, width=300)
        if st.button('Analizar imagen de demostración'):
            try:
                if image.size > 5 * 1024 * 1024:
                    raise ValueError('Tamaño no permitido')
                response = requests.post(api + '/predict-image',files={'file':(image.name,image.getvalue(),image.type)},headers=headers,timeout=120)
                response.raise_for_status()
                prediction=response.json()
                st.session_state.estado['visual']={'categoria':prediction['categoria']}
                st.warning(prediction['advertencia'])
                st.write('Categoría propuesta:', prediction['categoria'])
                st.caption('Escribe resultado en el chat para consultar al agente sobre esta imagen.')
            except (requests.RequestException,ValueError):
                st.error('No fue posible clasificar la imagen. Revisa el archivo o intenta más tarde.')
st.write('Hola! En qué te puedo ayudar?')
selected_message = None
options = [('Preparar una cotización', 'cotizar'), ('Ideas y sugerencias', 'quiero sugerencias'),
           ('Consultar mi pedido', 'consultar mi pedido'), ('Solicitar un cambio', 'solicitar un cambio')]
columns = st.columns(2)
for index, (label, command) in enumerate(options):
    if columns[index % 2].button(label, use_container_width=True):
        selected_message = command
if st.session_state.estado.get('capturando') and st.button('Cancelar cotización'):
    selected_message = 'cancelar'
if st.button('Borrar mi conversación'):
    st.session_state.estado = {}
    st.session_state.mensajes = []
    st.rerun()
for role, message in st.session_state.mensajes:
    with st.chat_message(role, avatar=str(LOGO) if role == 'assistant' else None):
        st.write(message)
typed_message = st.chat_input('Escribe aquí o elige una opción de arriba')
if message := (selected_message or typed_message):
    try:
        response = requests.post(api + '/chat', json={'mensaje': message, 'estado': st.session_state.estado}, headers=headers,timeout=20)
        data = response.json()
        response.raise_for_status()
    except (requests.RequestException, ValueError):
        st.error('El servicio no está disponible. Tu conversación no se ha modificado. Intenta más tarde.')
    else:
        st.session_state.estado = data['estado']
        st.session_state.mensajes.extend([('user', message), ('assistant', data['respuesta'])])
        st.rerun()
if st.session_state.estado.get('ultima_solicitud'):
    solicitud = st.session_state.estado['ultima_solicitud']
    st.subheader('Tu solicitud para Abril')
    st.text(request_summary(solicitud))
    st.info('Si tienes alguna idea en mente o una imagen de ejemplo, adjúntala en WhatsApp para que Abril la revise.')
    st.link_button('Continuar por WhatsApp con Abril', whatsapp_url(solicitud))
    st.caption('El botón abre un mensaje preparado. Revísalo y pulsa Enviar en WhatsApp. Esta app no confirma el envío ni la recepción y no adjunta imágenes automáticamente.')
    with st.expander('Ver datos técnicos de la solicitud'):
        st.json(solicitud)
else:
    st.link_button('Contactar a Abril por WhatsApp', whatsapp_url())
    st.caption('Abre WhatsApp para consultar un pedido o solicitar un cambio directamente con Abril.')
