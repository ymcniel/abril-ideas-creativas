"""Registra solo pruebas realmente ejecutadas, sin afirmar despliegue público."""
import io
import json
import platform
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
import requests
from backend_runtime import start_backend

def run():
    import test_app
    suite=unittest.defaultTestLoader.loadTestsFromModule(test_app)
    output=io.StringIO()
    result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
    url,key=start_backend()
    begin=time.perf_counter()
    response=requests.post(url+'/chat',json={'mensaje':'hola'},headers={'X-API-Key':key},timeout=30)
    elapsed=time.perf_counter()-begin
    unauthorized=requests.post(url+'/chat',json={'mensaje':'hola'},timeout=30)
    from streamlit.testing.v1 import AppTest
    ui=AppTest.from_file(str(Path(__file__).parent/'app.py')).run(timeout=30)
    assert not ui.exception
    ui.chat_input[0].set_value('hola').run(timeout=30)
    visible=not ui.exception and any('Hola. Soy' in x.value for x in ui.markdown)
    report={'fecha_utc':datetime.now(timezone.utc).isoformat(),'entorno':'Python local en entorno de desarrollo, no nube publicada',
        'python':platform.python_version(),'pruebas_unitarias':result.testsRun,'fallos':len(result.failures),'errores':len(result.errors),
        'http_saludo_estado':response.status_code,'http_saludo_accion':response.json().get('accion'),
        'http_saludo_segundos':elapsed,'http_sin_token_estado':unauthorized.status_code,
        'streamlit_chat_visible':visible,'registro':output.getvalue(),
        'limitacion':'Pruebas técnicas de escenarios definidos; no medición de satisfacción ni tasa de éxito de clientes reales. Latencia de una sola solicitud no es benchmark.'}
    target=Path(__file__).parent/'evidencias/pruebas_runtime.json'
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    assert result.wasSuccessful() and response.ok and unauthorized.status_code==401 and visible

if __name__=='__main__':run()
