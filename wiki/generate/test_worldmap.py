import struct
import unittest

from worldmap import World, close_groups, monster_places, png, read_map, town, unpacked

# A small world: "." is floor, "#" is rock, ">" leads down, "<" leads up. Items: 1 floor, 2 rock, 3 down, 4 up.
CAVES = {8: ['..#..',
             '.>#..',
             '..#..'],
         9: ['..#..',
             '..#..',
             '..#..']}


def world(floors):
    tiles = [(100 + x, 200 + y, z, [1] + {'.': [], '#': [2], '>': [3], '<': [4]}[c])
             for z, rows in floors.items() for y, row in enumerate(rows) for x, c in enumerate(row)]
    return World(tiles, {1: 24, 2: 86}, {2}, {3: 1, 4: -1})


class Map(unittest.TestCase):
    def test_read_map(self):
        # An area at 32000,31744,8 (31744 = 0x7C00) with two tiles. The first has a ground (FE is escaped)
        # and a bag with an item inside. The second is a house tile with flags.
        raw = (b'\0\0\0\0\xfe\x04\x00\x7d\x00\x7c\x08'
               b'\xfe\x05\x01\x02\x09\xfd\xfe\x01' b'\xfe\x06\x07\x00' b'\xfe\x06\x08\x00\xff' b'\xff' b'\xfe\x06\x09\x00\xff' b'\xff'
               b'\xfe\x0e\x03\x04\x01\0\0\0\x03\x01\0\0\0\x09\x05\x00\xff' b'\xff')
        self.assertEqual(list(read_map(raw)), [(32001, 31746, 8, [0x1FE, 7, 9]), (32003, 31748, 8, [5])])

    def test_colour_of_the_top_item(self):
        w = world(CAVES)
        self.assertEqual((w.x, w.y, w.width, w.height), (100, 200, 5, 3))
        self.assertEqual(list(w.pictures[8][:5]), [24, 24, 86, 24, 24])
        self.assertEqual(w.pictures[7], bytes(15))

    def test_png(self):
        data = png(2, 2, bytes([0, 1, 2, 215]))
        self.assertEqual(struct.unpack('>2I', data[16:24]), (2, 2))
        self.assertEqual(unpacked(data)[1], b'\0\0\1\0\2\xd7')
        self.assertIsNone(unpacked(None))


class Places(unittest.TestCase):
    def test_caves_are_joined_by_stairs_and_split_by_rock(self):
        w = world(CAVES)
        self.assertEqual(w.cave(100, 200, 8), w.cave(100, 200, 9))
        self.assertNotEqual(w.cave(100, 200, 8), w.cave(104, 200, 8))
        self.assertNotEqual(w.cave(104, 200, 8), w.cave(104, 200, 9))

    def test_name_of_a_cave(self):
        out = monster_places(world(CAVES), {
            'larva': [(100, 200, 8, 6, 60), (100, 200, 9, 1, 60), (104, 200, 8, 1, 60)],
            'scarab': [(101, 200, 8, 3, 60)],
            'rat': [(101, 202, 8, 1, 60)]})
        self.assertEqual([(p['amount'], p['cave'], p['z']) for p in out['larva']], [(7, 'larva', 8), (1, 'larva', 8)])
        self.assertEqual(out['scarab'][0]['cave'], 'larva')
        self.assertNotIn('cave', out['rat'][0])

    def test_above_ground_by_distance(self):
        a, b, c = (0, 0, 7, 1, 60), (30, 0, 6, 1, 60), (61, 0, 7, 1, 60)
        self.assertEqual(close_groups([a, b, c]), [[a, b], [c]])

    def test_town(self):
        self.assertEqual(town(32370, 32300), 'Thais')
        self.assertEqual(town(33180, 32579), 'Ankrahmun')  # closer to Darashia, but south of the mountains


if __name__ == '__main__':
    unittest.main()
