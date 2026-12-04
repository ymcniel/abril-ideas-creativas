"""Agente reactivo con estado explícito por sesión, sin pedidos automáticos."""
from datetime import date
import re
import unicodedata

FIELDS = ('producto', 'medidas', 'cantidad', 'color', 'fecha')
QUESTIONS = ('Claro, con gusto te ayudo! Qué producto tienes en mente?', 'Qué medidas necesitas en centímetros? Por ejemplo, 5 x 3 x 1.',
             'Cuántas piezas necesitas?', 'Qué color te gustaría?', 'Para qué fecha lo necesitas? Día/Mes/Año')
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
          'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
PRODUCT_FORMS = {
    'clickers': ('clicker', 'clickers'),
    'llaveros': ('llavero', 'llaveros'),
    'macetas': ('maceta', 'macetas'),
}
AFFIRMATIVES = ('si', 'ok', 'okay', 'claro', 'perfecto', 'me gusta', 'esta bien', 'de acuerdo', 'correcto')
QUOTE_COMMANDS = ('cotizar', 'presupuesto', 'quiero cotizar', 'preparar una cotizacion')
COLOR_WORD = (r'(?:amarill[oa]s?|azul(?:es)?|roj[oa]s?|rosas?|verdes?|morad[oa]s?|'
              r'violetas?|lilas?|blanc[oa]s?|negr[oa]s?|grises?|naranjas?|anaranjad[oa]s?|'
              r'beige|cremas?|nude|neutr[oa]s?|caf[eé]s?|marr[oó]n(?:es)?|'
              r'dorad[oa]s?|platead[oa]s?|turquesas?|transparentes?)'
              r'(?:\s+(?:marinos?|clar[oa]s?|oscur[oa]s?|pastel(?:es)?))?')
COLOR_PATTERN = re.compile(r'\b' + COLOR_WORD + r'\b(?:\s*(?:,|y|o|&|\+)\s*' + COLOR_WORD + r'\b)*', re.IGNORECASE)


def normalize_command(text):
    value = unicodedata.normalize('NFKD', text.lower())
    value = ''.join(c for c in value if not unicodedata.combining(c))
    return ' '.join(value.strip('¡!¿?. ').split())


def find_product(text):
    tokens = set(re.findall(r'[a-z]+', normalize_command(text)))
    return next((name for name, forms in PRODUCT_FORMS.items() if tokens.intersection(forms)), None)


def one_typo_away(word, target):
    """Una inserción, omisión, sustitución o inversión de dos letras contiguas."""
    if abs(len(word) - len(target)) > 1:
        return False
    if len(word) == len(target):
        different = [i for i, (a, b) in enumerate(zip(word, target)) if a != b]
        if len(different) <= 1:
            return True
        return (len(different) == 2 and different[1] == different[0] + 1
                and word[different[0]] == target[different[1]]
                and word[different[1]] == target[different[0]])
    longer, shorter = (word, target) if len(word) > len(target) else (target, word)
    return any(longer[:i] + longer[i + 1:] == shorter for i in range(len(longer)))


def suggest_product(text):
    """Solo propone una categoría cercana y única; nunca la acepta automáticamente."""
    tokens = re.findall(r'[a-z]+', normalize_command(text))
    candidates = {name for name, forms in PRODUCT_FORMS.items()
                  for token in tokens if len(token) >= 5
                  if any(one_typo_away(token, form) for form in forms)}
    return next(iter(candidates)) if len(candidates) == 1 else None


def remember_preferences(state, text):
    """Registra referencias explícitas; no interpreta negaciones o preguntas como elecciones."""
    normalized = normalize_command(text)
    if ('?' in text or re.search(r'\b(no|sin|ni)\b', normalized)
            or re.match(r'^(que|cual|como|hay|tienen|pueden|se puede)\b', normalized)):
        return None, None
    color_match = COLOR_PATTERN.search(text)
    color = color_match.group(0).strip() if color_match else None
    detail = text if re.search(
        r'\b(estilo|forma|diseno|tematica|geometric[oa]s?|minimalistas?|'
        r'con (?:caritas|flores|iniciales?|nombres?|figuras?))\b', normalized) else None
    if color:
        state['color_sugerido'] = color
    if detail:
        details = list(state.get('detalles_sugeridos') or [])
        if detail not in details:
            details.append(detail)
        state['detalles_sugeridos'] = details
    return color, detail


def start_quote(state):
    """El borrador mantiene un prefijo de FIELDS; el color se incorpora al llegar a ese paso."""
    chosen = state.get('producto_sugerido') if state.get('orientando') else None
    new_state = {'capturando': True, 'pendiente': {'producto': chosen} if chosen else {}}
    if chosen:
        for key in ('color_sugerido', 'detalles_sugeridos'):
            if state.get(key):
                new_state[key] = state[key]
        return QUESTIONS[1], new_state, 'cotizacion_desde_idea'
    return QUESTIONS[0], new_state, 'cotizacion'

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
        'ti': 'Para ti, podemos explorar llaveros, clickers o macetas! Cuál te interesa?',
    }[purpose]

def step(message, state, classify):
    state = dict(state or {})
    pending = dict(state.get('pendiente') or {})
    text = message.strip()
    command = text.lower().strip('¡!¿?. ')
    normalized = normalize_command(text)
    product = find_product(text)
    if command in ('cancelar', 'reiniciar'):
        return 'Solicitud cancelada.', {}, 'cancelar'
    if not text:
        return 'Escribe un mensaje para continuar.', state, 'entrada_vacia'
    if command in ('consultar mi pedido', 'estatus de mi pedido', 'solicitar un cambio', 'cambiar orden'):
        return ('Con gusto te oriento! Para consultar o cambiar un pedido, contacta a Abril por el canal donde lo realizaste. '
                'Este prototipo no está conectado al registro de pedidos y no puede confirmar estatus ni cambios. No compartas datos personales aquí.'), {}, 'orientacion_pedido'
    # Consultar la imagen es una interrupción, no el valor de un campo del pedido.
    # Se conserva el borrador y cualquier propuesta pendiente de confirmación.
    if normalized in ('resultado', 'que ves', 'que producto es'):
        category = (state.get('visual') or {}).get('categoria')
        if category not in PRODUCT_FORMS:
            return 'Analiza primero una imagen en la demostración académica para consultar su resultado.', state, 'sin_imagen'
        answer = (f'La imagen se clasificó como {category}. Es una propuesta experimental que debes confirmar; '
                  'no cambia los datos de tu solicitud ni adjunta la imagen a WhatsApp.')
        if state.get('capturando'):
            answer += ' Seguimos con tu solicitud. ' + QUESTIONS[len(pending)]
        else:
            answer += ' Escribe cotizar si deseas preparar una solicitud.'
        return answer, state, 'interpretar_imagen'
    if state.get('producto_por_confirmar'):
        proposed = state.pop('producto_por_confirmar')
        original = state.pop('mensaje_producto_por_confirmar', '')
        if normalized in AFFIRMATIVES and proposed in PRODUCT_FORMS:
            product = proposed
            text = original or proposed
            command = text.lower().strip('¡!¿?. ')
            normalized = normalize_command(text)
        elif normalized in ('no', 'no gracias'):
            return 'Gracias por aclararlo! Escribe el nombre del producto que buscas; también puede ser otro diseño para revisar con Abril.', state, 'corregir_producto'
        # Una respuesta distinta se procesa como un mensaje nuevo, sin aceptar la propuesta.
    if state.get('orientando'):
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
            state.pop('color_sugerido', None)
            state.pop('detalles_sugeridos', None)
            return ('Podemos explorar llaveros, clickers y macetas! Otros diseños necesitan revisión de Abril. '
                    'Cuál te interesa?'), state, 'mostrar_alternativas'
        if normalized in AFFIRMATIVES:
            if state.get('confirmar_cotizacion'):
                return start_quote(state)
            state['confirmar_cotizacion'] = True
            return 'Perfecto! Quieres que preparemos una solicitud de cotización? Responde sí o sigue contándome tu idea.', state, 'ofrecer_cotizacion'
        if normalized in ('no', 'no gracias'):
            state.pop('confirmar_cotizacion', None)
            return 'Sin problema! Podemos seguir explorando. Quieres ver otros productos o tienes otra pregunta?', state, 'seguir_explorando'
    if normalized in QUOTE_COMMANDS and state.get('capturando'):
        return 'Ya estamos preparando tu solicitud. ' + QUESTIONS[len(pending)], state, 'continuar_cotizacion'
    if normalized in QUOTE_COMMANDS:
        return start_quote(state)
    product_expected = state.get('orientando') or (state.get('capturando') and not pending)
    if not product and product_expected:
        proposed = suggest_product(text)
        if proposed:
            state['producto_por_confirmar'] = proposed
            state['mensaje_producto_por_confirmar'] = text
            return (f'Te refieres a {proposed}? Responde sí o escribe el nombre del producto que buscas.'), state, 'confirmar_producto'
    help_request = bool(re.search(r'\b(ayuda|sugerencias|ideas|sugieres|recomiend\w*)\b', normalized))
    article = 'las' if product == 'macetas' else 'los'
    pronoun = 'Las' if product == 'macetas' else 'Los'
    purpose = next((name for name, pattern in (
        ('decorar', r'\b(decorar|decoracion|decoración|decorativo|decorativa)\b'),
        ('regalar', r'\b(regalar|regalo|regalos|recuerdos|fiesta)\b'),
        ('organizar', r'\b(organizar|organizacion|ordenar)\b'),
        ('ti', r'\b(para mi|uso personal)\b'))
        if re.search(pattern, normalized)), None)
    if help_request and not state.get('orientando'):
        if product:
            state = {'orientando': True, 'producto_sugerido': product}
            remember_preferences(state, text)
            return (f'Claro! Busquemos ideas de {product}. {pronoun} buscas para ti o para regalar?'), state, 'sugerencias_producto'
        note = ' Dejamos la cotización actual; cuando decidas, pulsa Preparar una cotización para empezar de nuevo.' if state.get('capturando') else ''
        if purpose:
            state = {'orientando': True, 'proposito_sugerido': purpose}
        else:
            state = {'orientando': True}
        if purpose:
            return suggestion_for_purpose(purpose), state, 'sugerencias_proposito'
        return ('Vamos a buscar ideas! Podemos explorar llaveros para recuerdos, macetas para decorar o clickers. '
                'Son ideas de referencia; el diseño y la disponibilidad necesitan revisión. Es para regalar, decorar u organizar?' + note), {'orientando': True}, 'ayuda'
    if state.get('orientando'):
        state.pop('confirmar_cotizacion', None)
        if purpose:
            state['proposito_sugerido'] = purpose
        if product:
            previous_product = state.get('producto_sugerido')
            if product != previous_product:
                for key in ('idea_presentada', 'color_sugerido', 'detalles_sugeridos'):
                    state.pop(key, None)
            state['producto_sugerido'] = product
        chosen = state.get('producto_sugerido')
        color, detail = remember_preferences(state, text) if chosen else (None, None)
        if color or detail:
            reference = f'el color: {color}' if color else 'tu descripción del diseño'
            if color and detail:
                reference += ', además de tu descripción del diseño'
            return (f'Anoto {reference} como referencia para {chosen}! Lo conservaré al preparar tu solicitud; '
                    'Abril debe confirmar el diseño y la disponibilidad. Pulsa Preparar una cotización para continuar.'), state, 'guardar_preferencias'
        if product:
            if not state.get('proposito_sugerido') and state.get('idea_presentada') != chosen:
                return f'Claro! Te interesan {article} {product}. {pronoun} buscas para ti o para regalar?', state, 'sugerencias_producto'
        if chosen in ('clickers', 'llaveros', 'macetas'):
            if re.search(r'\b(tengo|ya tengo) (?:una )?idea\b', normalized):
                chosen_article = 'las' if chosen == 'macetas' else 'los'
                return (f'Cuéntame cómo imaginas {chosen_article} {chosen}! Puedes indicar el color o describir el estilo. '
                        'Guardaré esos detalles como referencia para la solicitud que revise Abril.'), state, 'pedir_detalles_idea'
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
                        'regalar': 'un llavero con una inicial o un clicker con una temática',
                        'ti': 'un llavero, un clicker o una maceta para uso personal'}[state['proposito_sugerido']]
                return (f'Podríamos explorar {idea}! Si buscas otra opción, escribe otros productos. '
                        'Abril debe revisar cualquier diseño antes de fabricarlo.'), state, 'sugerencias_aclaracion'
            return suggestion_for_purpose(state['proposito_sugerido']), state, 'sugerencias_proposito'
        return ('Con gusto! Para regalar podemos explorar llaveros o clickers; para decorar, macetas. '
                'Cuál de esos productos te interesa?'), state, 'sugerencias'
    if state.get('capturando'):
        field = FIELDS[len(pending)]
        value = text
        if field == 'producto' and product:
            value = product
            remember_preferences(state, text)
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
        if field == 'medidas' and value != 'pendientes de definir con Abril':
            signed_text = re.sub(r'([+-])\s+(?=\d)', r'\1', text.replace('−', '-').replace('–', '-'))
            dimensions = re.findall(r'[+-]?\d+(?:[.,]\d+)?', signed_text)
            if len(dimensions) < 2 or any(float(n.replace(',', '.')) <= 0 for n in dimensions):
                return 'Necesito al menos largo y ancho con valores mayores que cero, en centímetros. Puedes escribir, por ejemplo, 5 x 3 x 1. Si todavía no lo sabes, escribe ayuda.', state, 'error_medidas'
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
        saved_color = None
        if len(pending) == 3 and state.get('color_sugerido'):
            saved_color = state.pop('color_sugerido')
            pending['color'] = saved_color
        if len(pending) == len(FIELDS):
            request = {**pending, 'estado': 'pendiente_revision_Abril'}
            if state.get('detalles_sugeridos'):
                request['detalles'] = list(state['detalles_sugeridos'])
            state = {'ultima_solicitud': request}
            return 'Solicitud preparada para que Abril la revise. No se ha enviado al negocio ni confirmado un pedido.', state, 'solicitud_completa'
        state.update(capturando=True, pendiente=pending)
        note = f'Conservo el color que indicaste: {saved_color}. ' if saved_color else ''
        return note + QUESTIONS[len(pending)], state, 'captura_' + field
    if command in ('ayuda', 'menu', 'menú'):
        return 'Pregunta por productos, precios, personalización o entrega. Escribe cotizar para preparar una solicitud, o cancelar para borrarla.', state, 'ayuda'
    intent, similarity = classify(text)
    if intent == 'cotizacion':
        return start_quote(state)
    return ANSWERS.get(intent, 'No identifiqué la consulta. Escribe ayuda o reformula tu pregunta.'), state, intent
