"""Prepara un enlace; no envía mensajes ni confirma su entrega."""
from datetime import date
from urllib.parse import quote

ABRIL_WHATSAPP = '528112443810'

def request_summary(request):
    requested_date = str(request.get('fecha', 'Pendiente'))
    try:
        requested_date = date.fromisoformat(requested_date).strftime('%d/%m/%Y')
    except ValueError:
        pass
    lines = [
        'Hola, Abril! Me gustaría solicitar una cotización.',
        f"Producto: {request.get('producto', 'Pendiente')}",
        f"Medidas (cm): {request.get('medidas', 'Pendientes de definir con Abril')}",
        f"Cantidad: {request.get('cantidad', 'Pendiente')}",
        f"Color: {request.get('color', 'Pendiente')}",
        f'Fecha solicitada: {requested_date}',
    ]
    details = request.get('detalles', [])
    if isinstance(details, list):
        lines.extend(f'Detalle de referencia: {detail}' for detail in details if isinstance(detail, str) and detail.strip())
    lines.append('Quedo pendiente de que confirmes precio, disponibilidad y fecha de entrega.')
    return '\n'.join(lines)

def whatsapp_url(request=None):
    message = request_summary(request) if request else 'Hola, Abril! Me gustaría consultar sobre impresión 3D.'
    return f'https://wa.me/{ABRIL_WHATSAPP}?text={quote(message, safe="")}'
