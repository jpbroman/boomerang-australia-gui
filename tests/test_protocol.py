import json
import unittest

from core import Choice, Prompt
from core.frames import Answer, FrameReader, Hello, Message, encode_frame
from core.legacy import parse_legacy_prompt


class FrameTests(unittest.TestCase):
    def test_encode_and_parse(self):
        payload = '{"v":1,"structured":true,"ui":"web"}'
        frame_bytes = encode_frame('H', payload)
        self.assertEqual(frame_bytes[:4], f'H{len(payload.encode("utf-8"))}\n'.encode('ascii'))
        reader = FrameReader()
        self.assertIsNone(reader.next_frame())
        reader.feed(frame_bytes)
        frame = reader.next_frame()
        self.assertEqual(frame.kind, 'H')
        self.assertEqual(frame.text(), payload)

    def test_incremental_payload(self):
        data = encode_frame('M', 'hello')
        reader = FrameReader()
        reader.feed(data[:-2])
        self.assertIsNone(reader.next_frame())
        reader.feed(data[-2:])
        self.assertEqual(reader.next_frame().text(), 'hello')

    def test_utf8_length_is_bytes(self):
        data = encode_frame('M', 'å')
        self.assertTrue(data.startswith(b'M2\n'))


class PayloadTests(unittest.TestCase):
    def test_hello(self):
        decoded = json.loads(Hello(ui='desktop').payload())
        self.assertEqual(decoded, {'v': 1, 'structured': True, 'ui': 'desktop'})

    def test_prompt_round_trip(self):
        prompt = Prompt(
            'p1',
            'Choose a card to draft.',
            'cards',
            [Choice('A', 'Uluru', {'Region': 'Northern Territory'})],
        )
        restored = Prompt.from_json(prompt.payload())
        self.assertEqual(restored.id, 'p1')
        self.assertEqual(restored.mode, 'cards')
        self.assertEqual(restored.choices[0].attributes['Region'], 'Northern Territory')

    def test_answer(self):
        self.assertEqual(
            json.loads(Answer('p1', 'A').payload()), {'id': 'p1', 'value': 'A'}
        )


class LegacyTests(unittest.TestCase):
    def test_card_prompt(self):
        prompt = parse_legacy_prompt(
            '\nChoose a card to draft.\n'
            '  [A] Uluru (4), Northern Territory | - | Emus | Indigenous Culture\n'
            'Type a card letter or symbol: '
        )
        self.assertEqual(prompt.mode, 'cards')
        self.assertEqual(prompt.choices[0].id, 'A')
        self.assertEqual(prompt.choices[0].label, 'Uluru')
        self.assertEqual(prompt.choices[0].attributes['Activity'], 'Indigenous Culture')

    def test_number_prompt(self):
        prompt = parse_legacy_prompt(
            '\nChoose one activity to score.\n'
            '  0) Skip\n'
            '  1) Bushwalking, 3 points\n'
            'Type a number: '
        )
        self.assertEqual(prompt.mode, 'buttons')
        self.assertEqual(prompt.choices[1].id, '1')
        self.assertEqual(prompt.choices[1].attributes['Points'], '3')


if __name__ == '__main__':
    unittest.main()
