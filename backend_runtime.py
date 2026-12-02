"""Servidor WSGI interno: Streamlit utiliza la API Flask mediante HTTP real."""
import secrets
import socket
import threading
from waitress import create_server
from api import create_app

def start_backend():
    key = secrets.token_urlsafe(32)
    # Bind atómico a un puerto libre. Solo escucha dentro de la máquina.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(('127.0.0.1', 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    server = create_server(create_app(api_key=key), sockets=[sock], threads=2)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return f'http://127.0.0.1:{port}', key
