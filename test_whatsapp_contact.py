import unittest
from urllib.parse import urlparse, parse_qs
from whatsapp_contact import request_summary, whatsapp_url

class WhatsAppTests(unittest.TestCase):
    def test_summary_and_destination(self):
        data = dict(producto='macetas', medidas='5x7', cantidad=6,
                    color='crema y nude', fecha='2027-05-07')
        url = urlparse(whatsapp_url(data))
        self.assertEqual(url.netloc, 'wa.me')
        self.assertEqual(url.path, '/528112443810')
        self.assertEqual(parse_qs(url.query)['text'], [request_summary(data)])
        self.assertIn('07/05/2027', request_summary(data))
        self.assertIn('Cantidad: 6', request_summary(data))

    def test_encoding_and_no_automatic_send(self):
        data = dict(producto='llavero & inicial #A', color='azul + rosa')
        self.assertEqual(parse_qs(urlparse(whatsapp_url(data)).query)['text'][0], request_summary(data))
        self.assertIn('confirmes precio', request_summary(data))
        self.assertNotIn('pedido confirmado', request_summary(data))

    def test_general_contact_and_pending_measures(self):
        self.assertIn('impresión 3D', parse_qs(urlparse(whatsapp_url()).query)['text'][0])
        self.assertIn('Pendientes de definir con Abril', request_summary({'producto': 'macetas'}))

    def test_optional_style_details(self):
        data = dict(producto='macetas', detalles=['con caritas & flores'])
        message = parse_qs(urlparse(whatsapp_url(data)).query)['text'][0]
        self.assertIn('Detalle de referencia: con caritas & flores', message)
        self.assertNotIn('Detalle de referencia:', request_summary({'producto': 'macetas'}))

if __name__ == '__main__':
    unittest.main()
