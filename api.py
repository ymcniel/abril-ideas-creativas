import logging
import os
import secrets
import time
from threading import Lock
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from agent import step
from text_model import IntentModel
from vision import VisionModel
from PIL import UnidentifiedImageError, Image

def create_app(api_key=None):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 6 * 1024 * 1024
    model = IntentModel()
    vision = VisionModel()
    metrics = {'solicitudes': 0, 'errores': 0, 'tiempo_total_segundos': 0.0}
    lock = Lock()
    key = api_key if api_key is not None else os.environ.get('API_KEY', '')
    @app.before_request
    def start():
        request.started = time.perf_counter()
        if key and request.path != '/health' and not secrets.compare_digest(request.headers.get('X-API-Key',''),key):
            return jsonify(error='Acceso no autorizado.'), 401
    @app.after_request
    def measure(response):
        with lock:
            metrics['solicitudes'] += 1
            metrics['errores'] += int(response.status_code >= 400)
            metrics['tiempo_total_segundos'] += time.perf_counter() - request.started
        # No registrar texto, imágenes ni datos de cotizaciones.
        app.logger.info('ruta=%s estado=%s', request.path, response.status_code)
        return response
    @app.get('/health')
    def health():
        return jsonify(estado='ok', texto=model.name, visual='EfficientNet-B0 con carga diferida', prototipo=True)
    @app.get('/metrics')
    def metricas():
        with lock:
            return jsonify(dict(metrics))
    @app.post('/chat')
    def chat():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get('mensaje'), str):
            return jsonify(error='Envía un objeto JSON con mensaje de texto.'), 400
        message = data['mensaje']
        state = data.get('estado', {})
        if len(message) > 2000 or not isinstance(state, dict):
            return jsonify(error='Mensaje demasiado largo o estado inválido.'), 400
        if not isinstance(state.get('visual', {}), dict):
            return jsonify(error='Contexto visual inválido.'), 400
        # Estado transportado por cliente: nunca se interpreta como pedido autorizado.
        pending = state.get('pendiente', {})
        if not isinstance(pending, dict) or set(pending) != set(('producto','medidas','cantidad','color','fecha')[:len(pending)]) or len(pending) >= 5:
            return jsonify(error='Estado de conversación inválido. Reinicia la sesión.'), 400
        answer, state, action = step(message, state, model.classify)
        return jsonify(respuesta=answer, estado=state, accion=action)
    @app.post('/predict-image')
    def predict_image():
        file = request.files.get('file')
        if file is None:
            return jsonify(error='Selecciona una imagen JPG, PNG o WEBP.'), 400
        try:
            result = vision.predict(file.read())
        except (ValueError, UnidentifiedImageError, Image.DecompressionBombError, OSError):
            return jsonify(error='Imagen inválida, demasiado grande o no legible.'), 400
        return jsonify(result)
    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code
    @app.errorhandler(Exception)
    def unexpected(error):
        app.logger.error('Error interno de tipo %s', type(error).__name__)
        return jsonify(error='No fue posible completar la operación.'), 500
    return app

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    create_app().run(host='127.0.0.1', port=5000, debug=False)
