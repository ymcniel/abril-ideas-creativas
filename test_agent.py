"""Regresiones de conversación y enlace: no requieren Flask, CNN ni envíos externos."""
import copy
import unittest
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

from agent import FIELDS, step, suggest_product
from whatsapp_contact import request_summary, whatsapp_url


def unknown_classifier(text):
    return 'desconocido', 0.0


class ConversationTests(unittest.TestCase):
    def chat(self, text, state=None):
        original = copy.deepcopy(state)
        answer, result, action = step(text, state, unknown_classifier)
        self.assertEqual(state, original, 'No modificar el estado de la solicitud anterior')
        pending = result.get('pendiente', {})
        self.assertEqual(set(pending), set(FIELDS[:len(pending)]))
        self.assertLess(len(pending), len(FIELDS))
        return answer, result, action

    def suggestions(self, product='macetas'):
        _, state, _ = self.chat('quiero sugerencias')
        _, state, _ = self.chat(product, state)
        return state

    def yellow_pots(self):
        state = self.suggestions()
        _, state, _ = self.chat('para mi', state)
        answer, state, action = self.chat('tengo una idea en mente', state)
        self.assertEqual(action, 'pedir_detalles_idea')
        self.assertIn('Cuéntame', answer)
        self.assertIn('las macetas', answer)
        self.assertNotIn('los macetas', answer)
        answer, state, action = self.chat('amarillas', state)
        self.assertEqual(action, 'guardar_preferencias')
        self.assertEqual(state['color_sugerido'], 'amarillas')
        self.assertIn('amarillas', answer)
        return state

    def finish_quote(self, state, saved_color=True):
        self.assertEqual(state['pendiente'], {'producto': 'macetas'})
        _, state, action = self.chat('5 x 7 x 8', state)
        self.assertEqual(action, 'captura_medidas')
        _, unchanged, action = self.chat('0', state)
        self.assertEqual(action, 'error_cantidad')
        self.assertEqual(state, unchanged)
        answer, state, _ = self.chat('4', state)
        if saved_color:
            self.assertIn('Para qué fecha', answer)
        else:
            self.assertIn('Qué color', answer)
            _, state, _ = self.chat('azul', state)
        _, unchanged, action = self.chat('2000-01-01', state)
        self.assertEqual(action, 'error_fecha')
        self.assertEqual(state, unchanged)
        target = date.today() + timedelta(days=30)
        answer, state, action = self.chat(target.isoformat(), state)
        self.assertEqual(action, 'solicitud_completa')
        self.assertIn('No se ha enviado', answer)
        self.assertEqual(state['ultima_solicitud']['fecha'], target.isoformat())
        return state['ultima_solicitud']

    def test_screenshot_color_reaches_completed_quote_and_whatsapp(self):
        state = self.yellow_pots()
        answer, state, action = self.chat('cotizar', state)
        self.assertEqual(action, 'cotizacion_desde_idea')
        self.assertIn('Qué medidas', answer)
        request = self.finish_quote(state)
        self.assertEqual(request['color'], 'amarillas')
        self.assertEqual(request['cantidad'], 4)
        self.assertEqual(request['estado'], 'pendiente_revision_Abril')
        message = parse_qs(urlparse(whatsapp_url(request)).query)['text'][0]
        self.assertEqual(message, request_summary(request))
        for fragment in ('Producto: macetas', 'Color: amarillas', 'Cantidad: 4', 'Medidas (cm): 5 x 7 x 8'):
            self.assertIn(fragment, message)

    def test_confirmation_preserves_color(self):
        state = self.yellow_pots()
        _, state, action = self.chat('ok', state)
        self.assertEqual(action, 'ofrecer_cotizacion')
        _, state, action = self.chat('sí', state)
        self.assertEqual(action, 'cotizacion_desde_idea')
        self.assertEqual(self.finish_quote(state)['color'], 'amarillas')

    def test_repeated_color_does_not_repeat_generic_prompt(self):
        state = self.yellow_pots()
        answer, result, action = self.chat('amarillas', state)
        self.assertEqual(action, 'guardar_preferencias')
        self.assertNotIn('Puedes contarme el color', answer)
        self.assertEqual(result['color_sugerido'], 'amarillas')

    def test_color_combinations(self):
        for text, expected in [('me gustan amarillas', 'amarillas'),
                               ('crema y nude', 'crema y nude'),
                               ('azul marino', 'azul marino'),
                               ('las quiero café y rosa pastel', 'café y rosa pastel')]:
            with self.subTest(text=text):
                _, state, action = self.chat(text, self.suggestions())
                self.assertEqual(action, 'guardar_preferencias')
                self.assertEqual(state['color_sugerido'], expected)

    def test_changed_color_replaces_old_color(self):
        state = self.yellow_pots()
        _, state, _ = self.chat('mejor azules', state)
        self.assertEqual(state['color_sugerido'], 'azules')

    def test_negation_and_question_are_not_color_selections(self):
        for text in ('no quiero amarillas', 'sin amarillo', 'hay azules?', 'tienen rojo?',
                     'qué color recomiendas, azul o rosa', 'hay azules', 'tienen rojo'):
            with self.subTest(text=text):
                _, state, _ = self.chat(text, self.suggestions())
                self.assertNotIn('color_sugerido', state)

    def test_style_is_in_whatsapp_reference(self):
        state = self.yellow_pots()
        _, state, action = self.chat('con caritas y flores', state)
        self.assertEqual(action, 'guardar_preferencias')
        _, state, _ = self.chat('cotizar', state)
        request = self.finish_quote(state)
        self.assertEqual(request['detalles'], ['con caritas y flores'])
        self.assertIn('Detalle de referencia: con caritas y flores', request_summary(request))

    def test_typo_screenshot_requires_confirmation(self):
        _, state, _ = self.chat('quiero sugerencias')
        answer, state, action = self.chat('llavefros', state)
        self.assertEqual(action, 'confirmar_producto')
        self.assertIn('Te refieres a llaveros?', answer)
        self.assertNotIn('producto_sugerido', state)
        answer, state, action = self.chat('sí', state)
        self.assertEqual(action, 'sugerencias_producto')
        self.assertEqual(state['producto_sugerido'], 'llaveros')
        self.assertNotIn('producto_por_confirmar', state)
        self.assertIn('los llaveros', answer)

    def test_common_one_edit_product_typos(self):
        for typo, expected in [('llavefros', 'llaveros'), ('llavreos', 'llaveros'),
                               ('llaver', 'llaveros'), ('clikers', 'clickers'),
                               ('clickres', 'clickers'), ('maketas', 'macetas'),
                               ('macetsa', 'macetas')]:
            with self.subTest(typo=typo):
                self.assertEqual(suggest_product(typo), expected)

    def test_no_guesses_for_short_unrelated_or_ambiguous_input(self):
        for text in ('ok', 'azul', 'algo', 'organizador', 'silla', 'xyz123 zxq', 'llavreos y maketas'):
            with self.subTest(text=text):
                self.assertIsNone(suggest_product(text))

    def test_reject_typo_proposal(self):
        _, state, _ = self.chat('llavefros', self.suggestions())
        _, state, action = self.chat('no', state)
        self.assertEqual(action, 'corregir_producto')
        self.assertEqual(state['producto_sugerido'], 'macetas')
        self.assertNotIn('producto_por_confirmar', state)
        _, state, _ = self.chat('llaveros', state)
        self.assertEqual(state['producto_sugerido'], 'llaveros')

    def test_answer_with_different_product_instead_of_yes(self):
        _, state, _ = self.chat('llavefros', self.suggestions())
        _, state, _ = self.chat('clickers', state)
        self.assertEqual(state['producto_sugerido'], 'clickers')
        self.assertNotIn('producto_por_confirmar', state)

    def test_typo_with_color_is_not_saved_until_confirmation(self):
        state = self.suggestions('llaveros')
        _, state, action = self.chat('maketas amarillas', state)
        self.assertEqual(action, 'confirmar_producto')
        self.assertNotIn('color_sugerido', state)
        _, state, action = self.chat('sí', state)
        self.assertEqual(action, 'guardar_preferencias')
        self.assertEqual(state['producto_sugerido'], 'macetas')
        self.assertEqual(state['color_sugerido'], 'amarillas')

    def test_typo_during_quote_product_step(self):
        _, state, _ = self.chat('cotizar')
        _, state, action = self.chat('llavefros', state)
        self.assertEqual(action, 'confirmar_producto')
        self.assertEqual(state['pendiente'], {})
        answer, state, action = self.chat('sí', state)
        self.assertEqual(action, 'captura_producto')
        self.assertEqual(state['pendiente']['producto'], 'llaveros')
        self.assertIn('Qué medidas', answer)

    def test_typo_with_color_during_quote(self):
        _, state, _ = self.chat('cotizar')
        _, state, _ = self.chat('maketas amarillas', state)
        _, state, _ = self.chat('sí', state)
        self.assertEqual(self.finish_quote(state)['color'], 'amarillas')

    def test_numeric_and_date_fields_are_never_fuzzy_corrected(self):
        _, state, _ = self.chat('cotizar')
        _, state, _ = self.chat('macetas', state)
        _, state, action = self.chat('llavefros', state)
        self.assertEqual(action, 'error_medidas')
        _, state, _ = self.chat('5x7', state)
        _, state, action = self.chat('llavefros', state)
        self.assertEqual(action, 'error_cantidad')
        _, state, _ = self.chat('4', state)
        _, state, _ = self.chat('azul', state)
        _, state, action = self.chat('llavefros', state)
        self.assertEqual(action, 'error_fecha')

    def test_switch_product_clears_old_preferences(self):
        state = self.yellow_pots()
        _, state, _ = self.chat('con caritas', state)
        _, state, _ = self.chat('llaveros', state)
        self.assertEqual(state['producto_sugerido'], 'llaveros')
        self.assertNotIn('color_sugerido', state)
        self.assertNotIn('detalles_sugeridos', state)

    def test_alternatives_clear_product_specific_preferences(self):
        _, state, action = self.chat('otros productos', self.yellow_pots())
        self.assertEqual(action, 'mostrar_alternativas')
        self.assertNotIn('producto_sugerido', state)
        self.assertNotIn('color_sugerido', state)

    def test_without_saved_color_quote_still_asks_for_it(self):
        _, state, _ = self.chat('cotizar', self.suggestions())
        self.assertEqual(self.finish_quote(state, saved_color=False)['color'], 'azul')

    def test_cancel_clears_pending_correction_and_preferences(self):
        _, state, _ = self.chat('llavefros', self.yellow_pots())
        _, state, action = self.chat('cancelar', state)
        self.assertEqual(action, 'cancelar')
        self.assertEqual(state, {})

    def test_quote_button_while_capturing_does_not_become_slot_value(self):
        _, state, _ = self.chat('cotizar')
        answer, result, action = self.chat('cotizar', state)
        self.assertEqual(action, 'continuar_cotizacion')
        self.assertEqual(result, state)
        self.assertIn('Qué producto', answer)

    def test_prices_keep_context(self):
        state = self.yellow_pots()
        answer, result, action = self.chat('qué costo tienen?', state)
        self.assertEqual(action, 'precio')
        self.assertEqual(result, state)
        self.assertIn('Abril', answer)

    def test_unknown_measurements_can_still_be_left_pending(self):
        _, state, _ = self.chat('cotizar', self.suggestions())
        _, state, action = self.chat('No sé', state)
        self.assertEqual(action, 'ofrecer_medidas_pendientes')
        _, state, _ = self.chat('sí', state)
        self.assertEqual(state['pendiente']['medidas'], 'pendientes de definir con Abril')


if __name__ == '__main__':
    unittest.main(verbosity=2)
