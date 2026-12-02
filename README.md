# Abril Ideas Creativas

Prototipo académico de consultas y solicitudes de impresión 3D.
Yessica Xyomara Pérez García. Matrícula AL0731036. Profesor Mackenson Polché.

## Estado

Código integrado con pruebas locales, todavía no publicado ni listo como entrega
académica completa. Faltan ampliar y revisar permisos del conjunto visual,
verificar el despliegue público, capturar evidencias, grabar video y cerrar reporte.

## Arquitectura

Navegador → Streamlit → HTTP → API Flask con Waitress → agente y modelos.
El agente mantiene el estado por sesión, coordina la cotización y explica la
categoría de una foto al escribir `resultado` en el chat.

Por defecto Flask arranca dentro del mismo contenedor y escucha únicamente en
localhost con un token interno aleatorio. No depende de una computadora personal
encendida. Es una arquitectura de una instancia, no escalabilidad independiente.
También admite API_URL y API_KEY mediante entorno o secretos de Streamlit para
una API externa. No incluir secretos en el repositorio ni en capturas.

## Ejecutar localmente

Python 3.12 recomendado.

```bash
pip install -r requirements.txt
streamlit run app.py
```

La primera clasificación descarga pesos oficiales de EfficientNet-B0 ImageNet.
La cabeza models/capa_entrenada.pt es la del avance 2. No se redistribuyen las fotos.

## Publicar

1. Subir los archivos y carpetas del paquete a la raíz del repositorio GitHub.
   Deben verse app.py, requirements.txt, models y data; no subir solo el ZIP.
2. En Streamlit elegir Create app, repositorio ymcniel/abril-ideas-creativas,
   rama main, archivo app.py y Python 3.12.
3. No configurar secretos para el modo interno. Quitar API_URL/API_KEY de pruebas
   anteriores si existieran y se quiere usar la API interna.
4. Desplegar y probar chat, cotización e imagen. Guardar URL y capturas reales.

El arranque puede fallar por recursos o dependencias de la plataforma. El
despliegue no se considera verificado hasta probarlo desde la cuenta de la alumna.

Demo_Colab.ipynb permite una demostración temporal con Cloudflare Tunnel usando
el repositorio público. Ejecutar solo después de subir el código. La URL temporal
deja de funcionar al detener los procesos o desconectar el runtime. No sustituye
un servicio persistentemente disponible para evaluación.

## Datos y pruebas

Texto: 100 frases del avance 2 más 100 ejemplos académicos nuevos, no conversaciones
de clientes. Se aplican normalización, tokenización, stopwords y stemming español.
Se compara Naive Bayes con SVM mediante validación cruzada solo en entrenamiento
y se evalúa el seleccionado sobre 40 frases internas reservadas.

Visión: se reutiliza EfficientNet-B0 con la cabeza del avance 2, entrenada con 19
imágenes. No se ha ampliado ni reentrenado el conjunto visual, una limitación aún
pendiente. No contar aumentos artificiales como nuevas fotos independientes.

```bash
python evaluate_text.py
python -m unittest -v test_app
```

La validación cruzada inicial no es directamente comparable con el split anterior.
Las métricas del clasificador no son métricas de éxito del chatbot completo.
El rechazo por similitud es heurístico, no detección de dominio validada.
La puntuación visual no es certeza ni detecta fiablemente objetos desconocidos.

## Uso responsable

La API no guarda fotos, conversaciones ni solicitudes en disco. Streamlit mantiene
estado temporal por sesión. No introducir nombres, domicilios ni pagos. Borrar la
sesión no elimina registros técnicos del proveedor ni garantiza borrado forense.
No se realizan compras, cobros, envíos al negocio ni promesas de entrega.
Las medidas son texto; viabilidad física y permisos de diseños requieren revisión.

La API no tiene límites por usuario ni autenticación individual del público.
El token interno no impide acceso público al frontend. Hace falta endurecimiento
antes de un uso comercial. No publicar fotografías sin revisar autoría y permisos.

## Referencias técnicas

- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- https://flask.palletsprojects.com/en/stable/deploying/
- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://docs.pytorch.org/vision/stable/models/efficientnet.html
