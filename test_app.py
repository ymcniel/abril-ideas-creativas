import unittest
from datetime import date, timedelta
from api import create_app

class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()
    def chat(self, message, state=None):
        r = self.client.post('/chat', json={'mensaje': message, 'estado': state or {}})
        self.assertEqual(r.status_code, 200)
        return r.json
    def test_health(self):
        self.assertEqual(self.client.get('/health').status_code, 200)
    def test_invalid_json(self):
        for data in [[], None, {'mensaje': 5}]:
            self.assertEqual(self.client.post('/chat', json=data).status_code, 400)
    def test_unknown(self):
        self.assertEqual(self.chat('xyz123 zxq')['accion'], 'desconocido')
    def test_quote_and_validation(self):
        state = self.chat('cotizar')['estado']
        for text in ['llaveros', '5 x 3 x 1 cm']:
            state = self.chat(text, state)['estado']
        self.assertEqual(self.chat('0', state)['accion'], 'error_cantidad')
        state = self.chat('12', state)['estado']
        state = self.chat('azul', state)['estado']
        self.assertEqual(self.chat('2000-01-01', state)['accion'], 'error_fecha')
        result = self.chat(str(date.today() + timedelta(days=30)), state)
        self.assertEqual(result['accion'], 'solicitud_completa')
        self.assertEqual(result['estado']['ultima_solicitud']['cantidad'], 12)
    def test_cancel(self):
        self.assertEqual(self.chat('cancelar', self.chat('cotizar')['estado'])['estado'], {})
    def test_unknown_measurements_and_feminine_product(self):
        state = self.chat('quiero sugerencias')['estado']
        result = self.chat('macetas', state)
        self.assertIn('las macetas', result['respuesta'])
        self.assertIn('Las buscas', result['respuesta'])
        state = self.chat('cotizar')['estado']
        state = self.chat('maceta', state)['estado']
        result = self.chat('No sé', state)
        self.assertEqual(result['accion'], 'ofrecer_medidas_pendientes')
        self.assertNotIn('medidas', result['estado']['pendiente'])
        result = self.chat('sí', result['estado'])
        self.assertEqual(result['estado']['pendiente']['medidas'], 'pendientes de definir con Abril')
        self.assertIn('Cuántas piezas', result['respuesta'])
    def test_suggestion_alternatives_and_acceptance(self):
        state = self.chat('quiero sugerencias')['estado']
        state = self.chat('decorar', state)['estado']
        result = self.chat('que me sugieres?', state)
        self.assertNotIn('ese espacio', result['respuesta'])
        result = self.chat('que otros productos tienen?', result['estado'])
        self.assertEqual(result['accion'], 'mostrar_alternativas')
        self.assertIn('clickers', result['respuesta'])
        result = self.chat('una maceta', result['estado'])
        previous = result['respuesta']
        result = self.chat('maceta', result['estado'])
        self.assertNotEqual(result['respuesta'], previous)
        result = self.chat('ok', result['estado'])
        self.assertEqual(result['accion'], 'ofrecer_cotizacion')
        result = self.chat('sí', result['estado'])
        self.assertEqual(result['accion'], 'cotizacion_desde_idea')
        self.assertEqual(result['estado']['pendiente'], {'producto': 'macetas'})
    def test_commercial_questions_during_suggestions(self):
        state = self.chat('quiero sugerencias')['estado']
        state = self.chat('decorar', state)['estado']
        for message, action in [('cuanto costaria?', 'precio'), ('cuánto cuesta?', 'precio'),
                                ('cuánto tarda la entrega?', 'entrega'), ('cómo puedo pagar?', 'pago_contacto')]:
            result = self.chat(message, state)
            self.assertEqual(result['accion'], action)
            self.assertEqual(result['estado'], state)
            self.assertIn('Abril', result['respuesta'])
            self.assertNotIn('encargada', result['respuesta'])
    def test_suggestions_purpose_continuity(self):
        state = self.chat('quiero sugerencias')['estado']
        result = self.chat('que me recomiendas?', state)
        self.assertNotIn('Vamos a buscar ideas!', result['respuesta'])
        result = self.chat('decorar', result['estado'])
        self.assertEqual(result['estado']['proposito_sugerido'], 'decorar')
        self.assertIn('maceta', result['respuesta'])
        self.assertNotIn('clicker', result['respuesta'])
        result = self.chat('un escritorio', result['estado'])
        self.assertEqual(result['accion'], 'sugerencias_espacio')
        result = self.chat('clickers', result['estado'])
        self.assertEqual(result['estado']['producto_sugerido'], 'clickers')
        result = self.chat('para regalar', result['estado'])
        self.assertIn('clickers para regalar', result['respuesta'])
        result = self.chat('qué me recomiendas?', result['estado'])
        self.assertEqual(result['estado']['producto_sugerido'], 'clickers')
        self.assertEqual(result['estado']['proposito_sugerido'], 'regalar')
    def test_suggestions_keep_product(self):
        for product in ('clickers', 'llaveros', 'macetas'):
            state = self.chat('quiero sugerencias')['estado']
            result = self.chat(product, state)
            self.assertEqual(result['estado']['producto_sugerido'], product)
            self.assertIn(product, result['respuesta'])
            result = self.chat('para regalar', result['estado'])
            self.assertEqual(result['accion'], 'sugerencias_contexto')
            self.assertIn(product, result['respuesta'])
        result = self.chat('quiero sugerencias de clickers')
        self.assertEqual(result['estado']['producto_sugerido'], 'clickers')
    def test_flexible_dates(self):
        from agent import parse_delivery_date
        year = date.today().year + 1
        for text in [f'25-05-{year}', f'25/05/{year}', f'25-mayo-{year}',
                     f'25 de mayo de {year}', f'{year}-05-25']:
            parsed, ambiguous = parse_delivery_date(text)
            self.assertEqual(parsed, date(year, 5, 25))
            self.assertFalse(ambiguous)
        for text in [f'31-02-{year}', '25/05/27', '2000-01-01']:
            with self.assertRaises(ValueError):
                parse_delivery_date(text)
    def test_date_confirmation(self):
        year = date.today().year + 1
        state = {'capturando': True, 'pendiente': dict(producto='llavero', medidas='5x3x1', cantidad=1, color='azul')}
        result = self.chat(f'05/06/{year}', state)
        self.assertEqual(result['accion'], 'confirmar_fecha')
        self.assertIn('5 de junio', result['respuesta'])
        result = self.chat('sí', result['estado'])
        self.assertEqual(result['accion'], 'solicitud_completa')
        self.assertEqual(result['estado']['ultima_solicitud']['fecha'], f'{year}-06-05')
    def test_help_interrupts_quote(self):
        state = self.chat('cotizar')['estado']
        result = self.chat('quiero sugerencias', state)
        self.assertEqual(result['accion'], 'ayuda')
        self.assertNotIn('pendiente', result['estado'])
    def test_measurements_and_order_guidance(self):
        state = self.chat('cotizar')['estado']
        state = self.chat('llavero', state)['estado']
        self.assertEqual(self.chat('algo no tan grande', state)['accion'], 'error_medidas')
        for text in ['consultar mi pedido', 'solicitar un cambio']:
            result = self.chat(text, state)
            self.assertEqual(result['accion'], 'orientacion_pedido')
            self.assertNotIn('pendiente', result['estado'])
    def test_sessions_isolated(self):
        self.chat('cotizar')
        self.assertNotIn('pendiente', self.chat('hola')['estado'])
    def test_bad_state(self):
        self.assertEqual(self.client.post('/chat', json={'mensaje':'hola','estado':{'pendiente':{'fecha':'x'}}}).status_code,400)
    def test_image_missing(self):
        self.assertEqual(self.client.post('/predict-image').status_code,400)
    def test_image_invalid(self):
        import io
        self.assertEqual(self.client.post('/predict-image',data={'file':(io.BytesIO(b'not image'),'fake.jpg')}).status_code,400)
    def test_visual_context(self):
        r=self.chat('resultado',{'visual':{'categoria':'macetas'}})
        self.assertEqual(r['accion'],'interpretar_imagen')
        self.assertIn('macetas',r['respuesta'])

    def test_visual_query_preserves_every_quote_step_and_suggestions(self):
        values = [('producto', 'llaveros'), ('medidas', '5x7'), ('cantidad', 4), ('color', 'azul')]
        states = [{'orientando': True, 'producto_sugerido': 'llaveros'},
                  {'orientando': True, 'producto_por_confirmar': 'llaveros',
                   'mensaje_producto_por_confirmar': 'llavefros'}]
        states.extend({'capturando': True, 'pendiente': dict(values[:i])} for i in range(5))
        for state in states:
            state['visual'] = {'categoria': 'macetas'}
            with self.subTest(state=state):
                result = self.chat('resultado', state)
                self.assertEqual(result['accion'], 'interpretar_imagen')
                self.assertEqual(result['estado'], state)
                self.assertIn('macetas', result['respuesta'])

    def test_visual_query_without_image_is_not_saved_as_product(self):
        state = {'capturando': True, 'pendiente': {}}
        result = self.chat('resultado', state)
        self.assertEqual(result['accion'], 'sin_imagen')
        self.assertEqual(result['estado'], state)

    def test_negative_or_zero_measurements_are_rejected(self):
        state = {'capturando': True, 'pendiente': {'producto': 'macetas'}}
        for message in ('-5x7', '5 x -7', '−5 x 7', '5 x –7', '- 5 x 7', '5 x 0'):
            with self.subTest(message=message):
                result = self.chat(message, state)
                self.assertEqual(result['accion'], 'error_medidas')
                self.assertEqual(result['estado'], state)
        for message in ('5x7', '5 x 7 x 8 cm', '5,5 x 7,2'):
            with self.subTest(message=message):
                self.assertEqual(self.chat(message, state)['accion'], 'captura_medidas')

if __name__ == '__main__':
    unittest.main(verbosity=2)
