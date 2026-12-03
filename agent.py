"""Agente reactivo con estado explícito por sesión, sin pedidos automáticos."""
from datetime import date
import re
import unicodedata

FIELDS = ('producto', 'medidas', 'cantidad', 'color', 'fecha')
QUESTIONS = ('Claro, con gusto te ayudo! Qué producto tienes en mente?', 'Qué medidas necesitas en centímetros? Por ejemplo, 5 x 3 x 1.',
             'Cuántas piezas necesitas?', 'Qué color te gustaría?', 'Para qué fecha lo necesitas? Día/Mes/Año')
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
          'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')

def parse_delivery_date(text):
    """Formatos explícitos; números locales siempre día-mes-año."""
    value = unicodedata.normalize('NFKD', text.lower().strip())
    value = ''.join(c for c in value if not unicodedata.combining(c))
    value = re.sub(r'\bde\b', ' ', value)
    parts = re.split(r'[\s/.,-]+', value.strip())
    if len(parts) != 3:
        raise ValueError('Formato no reconocido')
    a, b, c = parts
    named = {name: i + 1 for i, name in enumerate(MONTHS)}
    named['setiembre'] = 9
    named.update({name[:3]: i + 1 for i, name in enumerate(MONTHS)})
    if len(a) == 4 and a.isdecimal() and b.isdecimal() and c.isdecimal():
        year, month, day = int(a), int(b), int(c)
        ambiguous = False
    else:
        if not a.isdecimal() or not c.isdecimal() or len(c) != 4:
            raise ValueError('Indica el año completo')
        day, year = int(a), int(c)
        month = int(b) if b.isdecimal() else named.get(b, 0)
        ambiguous = b.isdecimal() and 1 <= day <= 12 and day != month
    parsed = date(year, month, day)
    if parsed < date.today():
        raise ValueError('Fecha pasada')
    return parsed, ambiguous
ANSWERS = {
 'saludo': 'Hola. Soy el asistente de Abril Ideas Creativas. Puedo orientarte o reunir una solicitud de cotización.',
 'despedida': 'Gracias por consultar Abril Ideas Creativas.',
 'productos': 'Este prototipo reconoce llaveros, clickers y macetas. Otros diseños requieren revisión de Abril.',
 'precio': 'El precio depende del diseño, medidas y cantidad. Escribe cotizar para preparar una solicitud.',
 'personalizacion': 'Describe tu idea. Abril debe confirmar su viabilidad y los permisos del diseño.',
 'material_color': 'Indica material, color y uso deseados. La disponibilidad debe confirmarla Abril.',
 'medidas_archivo': 'Indica las dimensiones y si cuentas con STL o 3MF. Este formulario solo recibe imágenes de referencia.',
 'entrega': 'La fecha y modalidad de entrega requieren confirmación humana; el asistente no promete plazos.',
 'pago_contacto': 'Los pagos y el contacto comercial deben confirmarse con Abril. Aquí no se realizan cobros.',
}

def suggestion_for_purpose(purpose):
    return {
        'decorar': 'Para decorar, podríamos explorar una maceta! La quieres para un escritorio, una repisa u otro espacio? Si ya tienes otro producto en mente, cuéntame cuál.',
        'regalar': 'Para regalar, podemos explorar un llavero personalizado o un clicker! Cuál de los dos te interesa?',
        'organizar': 'Para organizar, podríamos explorar un organizador a medida! Es para un escritorio, maquillaje u otro uso? El diseño necesita revisión de Abril.',
    }[purpose]

def step(message, state, classify):
    state = dict(state or {})
    pending = dict(state.get('pendiente') or {})
    text = message.strip()
    command = text.lower().strip('¡!¿?. ')
    if command in ('cancelar', 'reiniciar'):
        return 'Solicitud cancelada.', {}, 'cancelar'
    if not text:
        return 'Escribe un mensaje para continuar.', state, 'entrada_vacia'
    if command in ('consultar mi pedido', 'estatus de mi pedido', 'solicitar un cambio', 'cambiar orden'):
        return ('Con gusto te oriento! Para consultar o cambiar un pedido, contacta a Abril por el canal donde lo realizaste. '
                'Este prototipo no está conectado al registro de pedidos y no puede confirmar estatus ni cambios. No compartas datos personales aquí.'), {}, 'orientacion_pedido'
    if state.get('orientando'):
        normalized = ''.join(c for c in unicodedata.normalize('NFKD', command)
                             if not unicodedata.combining(c))
        if re.search(r'\b(precio|precios|cuesta|cuestan|costaria|costarian|costo|costos|vale|valen)\b', normalized):
            return ('El precio depende del diseño, las medidas y la cantidad. Podemos preparar una solicitud '
                    'para que Abril la revise! Pulsa Preparar una cotización si quieres continuar.'), state, 'precio'
        if re.search(r'\b(entrega|envio|envios|plazo|tarda|tardan|demora)\b', normalized):
            return ('Abril debe confirmar la fecha y la modalidad de entrega según el diseño y la cantidad. '
                    'Aquí no puedo prometer un plazo. Puedes preparar una cotización para indicar la fecha que necesitas.'), state, 'entrega'
        if re.search(r'\b(pagar|pago|pagos|deposito|transferencia)\b', normalized):
            return ('Para pagar, primero confirma la cotización y las instrucciones directamente con Abril. '
                    'Este prototipo no recibe pagos ni datos bancarios.'), state, 'pago_contacto'
        if re.search(r'\b(productos|catalogo|alternativas|opciones)\b', normalized) or normalized in ('otra cosa', 'algo diferente'):
            state.pop('producto_sugerido', None)
            state.pop('idea_presentada', None)
            return ('Podemos explorar llaveros, clickers y macetas! Otros diseños necesitan revisión de Abril. '
                    'Cuál te interesa?'), state, 'mostrar_alternativas'
        if normalized in ('ok', 'okay', 'si', 'claro', 'perfecto', 'me gusta', 'esta bien', 'de acuerdo'):
            if state.get('confirmar_cotizacion'):
                chosen = state.get('producto_sugerido')
                if chosen:
                    return QUESTIONS[1], {'capturando': True, 'pendiente': {'producto': chosen}}, 'cotizacion_desde_idea'
                return QUESTIONS[0], {'capturando': True, 'pendiente': {}}, 'cotizacion'
            state['confirmar_cotizacion'] = True
            return 'Perfecto! Quieres que preparemos una solicitud de cotización? Responde sí o sigue contándome tu idea.', state, 'ofrecer_cotizacion'
        if normalized in ('no', 'no gracias'):
            state.pop('confirmar_cotizacion', None)
            return 'Sin problema! Podemos seguir explorando. Quieres ver otros productos o tienes otra pregunta?', state, 'seguir_explorando'
    help_request = bool(re.search(r'\b(ayuda|sugerencias|ideas|recomiend\w*)\b', command))
    product = next((name for name, pattern in (
        ('clickers', r'\bclickers?\b'), ('llaveros', r'\bllaveros?\b'),
        ('macetas', r'\bmacetas?\b')) if re.search(pattern, command)), None)
    article = 'las' if product == 'macetas' else 'los'
    pronoun = 'Las' if product == 'macetas' else 'Los'
    purpose = next((name for name, pattern in (
        ('decorar', r'\b(decorar|decoracion|decoración|decorativo|decorativa)\b'),
        ('regalar', r'\b(regalar|regalo|regalos|recuerdos|fiesta)\b'),
        ('organizar', r'\b(organizar|organizacion|organización|ordenar)\b'))
        if re.search(pattern, command)), None)
    if help_request and not state.get('orientando'):
        if product:
            return (f'Claro! Busquemos ideas de {product}. {pronoun} buscas para ti o para regalar?'), {'orientando': True, 'producto_sugerido': product}, 'sugerencias_producto'
        note = ' Dejamos la cotización actual; cuando decidas, pulsa Preparar una cotización para empezar de nuevo.' if state.get('capturando') else ''
        if purpose:
            state = {'orientando': True, 'proposito_sugerido': purpose}
        else:
            state = {'orientando': True}
        if purpose:
            return suggestion_for_purpose(purpose), state, 'sugerencias_proposito'
        return ('Vamos a buscar ideas! Podemos explorar llaveros para recuerdos, macetas para decorar o clickers. '
                'Son ideas de referencia; el diseño y la disponibilidad necesitan revisión. Es para regalar, decorar u organizar?' + note), {'orientando': True}, 'ayuda'
    if state.get('orientando') and command not in ('cotizar', 'presupuesto', 'quiero cotizar'):
        state.pop('confirmar_cotizacion', None)
        if purpose:
            state['proposito_sugerido'] = purpose
        if product:
            state['producto_sugerido'] = product
            if not state.get('proposito_sugerido'):
                return f'Claro! Te interesan {article} {product}. {pronoun} buscas para ti o para regalar?', state, 'sugerencias_producto'
        chosen = state.get('producto_sugerido')
        if chosen in ('clickers', 'llaveros', 'macetas'):
            if state.get('idea_presentada') == chosen and not purpose and not help_request:
                return (f'Seguimos con {chosen}! Puedes contarme el color o estilo que te gustaría, preguntar por precio o entrega, '
                        'o pulsar Preparar una cotización.'), state, 'continuar_producto'
            ideas = {
                'clickers': 'podrías explorar una combinación de colores o una temática que le guste a quien lo recibirá',
                'llaveros': 'podrías explorar una inicial, una figura sencilla o una temática para el recuerdo',
                'macetas': 'podrías explorar una forma geométrica o colores que combinen con el espacio',
            }
            context = f" para {state['proposito_sugerido']}" if state.get('proposito_sugerido') else ''
            state['idea_presentada'] = chosen
            return (f'Como idea de {chosen}{context}, {ideas[chosen]}. Son propuestas para revisar con Abril, no diseños confirmados. '
                    'Si quieres preparar una solicitud, pulsa Preparar una cotización.'), state, 'sugerencias_contexto'
        if state.get('proposito_sugerido'):
            if not purpose and not help_request and re.search(r'\b(escritorio|repisa|sala|recamara|recámara|oficina|cocina|mesa|habitacion|habitación|balcon|balcón)\b', command):
                use = state['proposito_sugerido']
                if use == 'decorar':
                    return ('Para ese espacio, una maceta de forma geométrica o de colores neutros podría ser un punto de partida! '
                            'La forma y las medidas deben revisarse antes de fabricar. Si te interesa una maceta, escribe maceta; '
                            'también puedes decirme otro producto.'), state, 'sugerencias_espacio'
                if use == 'organizar':
                    return ('Para ese uso, podríamos explorar compartimentos o separadores a medida! '
                            'Abril debe revisar el diseño. Pulsa Preparar una cotización si quieres reunir los detalles.'), state, 'sugerencias_uso'
            if not purpose:
                idea = {'decorar': 'una maceta geométrica o una combinación de colores',
                        'organizar': 'un diseño con separadores a medida',
                        'regalar': 'un llavero con una inicial o un clicker con una temática'}[state['proposito_sugerido']]
                return (f'Podríamos explorar {idea}! Si buscas otra opción, escribe otros productos. '
                        'Abril debe revisar cualquier diseño antes de fabricarlo.'), state, 'sugerencias_aclaracion'
            return suggestion_for_purpose(state['proposito_sugerido']), state, 'sugerencias_proposito'
        return ('Con gusto! Para regalar podemos explorar llaveros o clickers; para decorar, macetas. '
                'Cuál de esos productos te interesa?'), state, 'sugerencias'
    if state.get('capturando'):
        field = FIELDS[len(pending)]
        value = text
        normalized = ''.join(c for c in unicodedata.normalize('NFKD', command) if not unicodedata.combining(c))
        if field == 'medidas':
            if normalized in ('no se', 'no lo se', 'no las se', 'no tengo medidas', 'no tengo las medidas', 'aun no se', 'todavia no se'):
                state['ofrecer_medidas_pendientes'] = True
                return ('No te preocupes! Puedes medir el espacio donde lo quieres colocar. '
                        'Si aún no tienes las medidas, quieres dejarlas pendientes para revisarlas con Abril? '
                        'Responde sí o escribe las medidas si ya las tienes.'), state, 'ofrecer_medidas_pendientes'
            if state.get('ofrecer_medidas_pendientes') and normalized == 'no':
                state.pop('ofrecer_medidas_pendientes', None)
                return QUESTIONS[1], state, 'solicitar_medidas'
            if state.get('ofrecer_medidas_pendientes') and normalized in ('si', 'ok', 'de acuerdo'):
                value = 'pendientes de definir con Abril'
                state.pop('ofrecer_medidas_pendientes', None)
            elif normalized in ('dejar pendientes', 'medidas pendientes'):
                value = 'pendientes de definir con Abril'
                state.pop('ofrecer_medidas_pendientes', None)
        if field == 'medidas' and value != 'pendientes de definir con Abril' and (len(re.findall(r'\d+(?:[.,]\d+)?', text)) < 2 or any(float(n.replace(',', '.')) <= 0 for n in re.findall(r'\d+(?:[.,]\d+)?', text))):
            return 'Necesito al menos largo y ancho en centímetros para continuar. Puedes escribir, por ejemplo, 5 x 3 x 1. Si todavía no lo sabes, escribe ayuda.', state, 'error_medidas'
        if field == 'medidas':
            state.pop('ofrecer_medidas_pendientes', None)
        if field == 'cantidad':
            if not text.isdecimal() or not 0 < int(text) <= 10000:
                return 'Escribe una cantidad entera entre 1 y 10000.', state, 'error_cantidad'
            value = int(text)
        if field == 'fecha':
            try:
                if state.get('fecha_por_confirmar') and command in ('si', 'sí', 'confirmar', 'correcto'):
                    parsed, ambiguous = parse_delivery_date(state['fecha_por_confirmar'])
                elif state.get('fecha_por_confirmar') and command == 'no':
                    state.pop('fecha_por_confirmar', None)
                    return QUESTIONS[-1], state, 'corregir_fecha'
                else:
                    parsed, ambiguous = parse_delivery_date(text)
                if ambiguous:
                    state['fecha_por_confirmar'] = parsed.isoformat()
                    return (f'Te refieres al {parsed.day} de {MONTHS[parsed.month - 1]} de {parsed.year}? '
                            'Responde sí o escribe la fecha correcta.'), state, 'confirmar_fecha'
                value = parsed.isoformat()
                state.pop('fecha_por_confirmar', None)
            except ValueError:
                return 'No pude identificar una fecha válida que no haya pasado. Escríbela con el año completo, por ejemplo: 25 de mayo de 2027.', state, 'error_fecha'
        pending[field] = value
        if len(pending) == len(FIELDS):
            state = {'ultima_solicitud': {**pending, 'estado': 'pendiente_revision_Abril'}}
            return 'Solicitud preparada para que Abril la revise. No se ha enviado al negocio ni confirmado un pedido.', state, 'solicitud_completa'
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
