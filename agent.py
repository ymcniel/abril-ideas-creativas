"""Agente reactivo con estado explícito por sesión, sin pedidos automáticos."""
from datetime import date
import re

FIELDS = ('producto', 'medidas', 'cantidad', 'color', 'fecha')
QUESTIONS = ('¿Qué producto necesitas?', 'Indica las medidas en centímetros.',
             '¿Cuántas piezas necesitas?', '¿Qué color deseas?', '¿Para qué fecha? Usa AAAA-MM-DD.')
ANSWERS = {
 'saludo': 'Hola. Soy el asistente de Abril Ideas Creativas. Puedo orientarte o reunir una solicitud de cotización.',
 'despedida': 'Gracias por consultar Abril Ideas Creativas.',
 'productos': 'Este prototipo reconoce llaveros, clickers y macetas. Otros diseños requieren revisión de la encargada.',
 'precio': 'El precio depende del diseño, medidas y cantidad. Escribe cotizar para preparar una solicitud.',
 'personalizacion': 'Describe tu idea. La encargada debe confirmar su viabilidad y los permisos del diseño.',
 'material_color': 'Indica material, color y uso deseados. La disponibilidad debe confirmarla la encargada.',
 'medidas_archivo': 'Indica las dimensiones y si cuentas con STL o 3MF. Este formulario solo recibe imágenes de referencia.',
 'entrega': 'La fecha y modalidad de entrega requieren confirmación humana; el asistente no promete plazos.',
 'pago_contacto': 'Los pagos y el contacto comercial deben confirmarse con la encargada. Aquí no se realizan cobros.',
}

def step(message, state, classify):
    state = dict(state or {})
    pending = dict(state.get('pendiente') or {})
    text = message.strip()
    command = text.lower().strip('¡!¿?. ')
    if command in ('cancelar', 'reiniciar'):
        return 'Solicitud cancelada.', {}, 'cancelar'
    if not text:
        return 'Escribe un mensaje para continuar.', state, 'entrada_vacia'
    if state.get('capturando'):
        field = FIELDS[len(pending)]
        value = text
        if field == 'cantidad':
            if not text.isdecimal() or not 0 < int(text) <= 10000:
                return 'Escribe una cantidad entera entre 1 y 10000.', state, 'error_cantidad'
            value = int(text)
        if field == 'fecha':
            try:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
                    raise ValueError()
                if date.fromisoformat(text) < date.today():
                    raise ValueError()
            except ValueError:
                return 'Usa una fecha válida, no pasada, en formato AAAA-MM-DD.', state, 'error_fecha'
        pending[field] = value
        if len(pending) == len(FIELDS):
            state = {'ultima_solicitud': {**pending, 'estado': 'pendiente_revision_humana'}}
            return 'Solicitud preparada para revisión humana. No se ha enviado al negocio ni confirmado un pedido.', state, 'solicitud_completa'
        state.update(capturando=True, pendiente=pending)
        return QUESTIONS[len(pending)], state, 'captura_' + field
    if command in ('cotizar', 'presupuesto', 'quiero cotizar'):
        return QUESTIONS[0], {'capturando': True, 'pendiente': {}}, 'cotizacion'
    if command in ('ayuda', 'menu', 'menú'):
        return 'Pregunta por productos, precios, personalización o entrega. Escribe cotizar para preparar una solicitud, o cancelar para borrarla.', state, 'ayuda'
    if command in ('resultado', 'que ves', 'qué ves', 'que producto es', 'qué producto es') and state.get('visual'):
        category = state['visual'].get('categoria')
        if category not in ('llaveros','macetas','clickers'):
            return 'Clasifica una imagen válida primero.', state, 'sin_imagen'
        return f'La imagen se clasificó como {category}. Es una propuesta experimental que debes confirmar. Escribe cotizar si deseas preparar una solicitud.', state, 'interpretar_imagen'
    intent, similarity = classify(text)
    if intent == 'cotizacion':
        return QUESTIONS[0], {'capturando': True, 'pendiente': {}}, intent
    return ANSWERS.get(intent, 'No identifiqué la consulta. Escribe ayuda o reformula tu pregunta.'), state, intent
