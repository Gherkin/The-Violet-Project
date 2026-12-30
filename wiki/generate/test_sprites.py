import struct
import unittest

from sprites import decode, outfit_colour


class Sprites(unittest.TestCase):
    def test_decode(self):
        out = decode(struct.pack('<2H', 3, 2) + b'\x01\x02\x03\x04\x05\x06' + struct.pack('<2H', 1, 1) + b'\x07\x08\x09')
        self.assertEqual(len(out), 32*32*4)
        self.assertEqual(out[:28], bytes(12) + b'\x01\x02\x03\xff\x04\x05\x06\xff' + bytes(4) + b'\x07\x08\x09\xff')
        self.assertFalse(any(out[28:]))

    def test_outfit_colours(self):
        self.assertEqual(outfit_colour(0), (255, 255, 255))
        self.assertEqual(outfit_colour(114), (36, 36, 36))
        self.assertEqual(outfit_colour(94), (255, 0, 0))  # row 4, hue 18/18


if __name__ == '__main__':
    unittest.main()
