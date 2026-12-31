import unittest

from items import absorbs, find_on_map, jewelry, kind_of, parse_quests, place, shop_rows, weapon

LUA = '''local chests = {
	[1100] = {
		storageValue = 100,
		item = {id = 1987, count = 1}, -- a bag
		content = {
			{id = 1955, count = 1, text = "a } {id = 5}"}, -- a book
			{id = 2145, count = 7}, -- a small diamond
		},
	},
	--[[[1203] = {
		storageValue = 203,
		item = {id = 1990, count = 1}, -- a present
	},]]--
}
local armorQuest = {
	storageValue = 203,
	item = {id = 2494, count = 1}, -- a demon armor
}
		if fromPosition.x == 1 and fromPosition.y == 2 and fromPosition.z == 3 then
			return onUseQuest(player, item, armorQuest)
'''


class Quests(unittest.TestCase):
    def test_rewards(self):
        chests, fixed = parse_quests(LUA)
        self.assertEqual(chests, {1100: (100, [(1987, 1), (1955, 1), (2145, 7)])})
        self.assertEqual(fixed, {(1, 2, 3): (203, [(2494, 1)])})

    def test_find_on_map(self):
        # Area at 32000,31744,8 (31744 = 0x7C00). The tile is at +254,+5, and action 1021 has the byte FD.
        raw = b'\xfe\x04\x00\x7d\x00\x7c\x08\xfe\x05\xfd\xfe\x05\xfe\x06\xcc\x06\x04\xfd\xfd\x03\xff\xff\xff'
        self.assertEqual(find_on_map(raw, 1021), [((32254, 31749, 8), 1740)])
        self.assertEqual(find_on_map(raw, 1022), [])


class Places(unittest.TestCase):
    def test_rookgaard_is_an_island(self):
        self.assertEqual(place(32177, 32219, 7), '80 tiles east of Rookgaard, on the ground floor')
        self.assertIn('of Thais', place(32226, 32265, 10))


class Weapons(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(kind_of(dict(name='tempest rod', weapontype='wand')), 'rods')
        self.assertEqual(kind_of(dict(name='wand of plague', weapontype='wand')), 'wands')
        self.assertEqual(kind_of(dict(name='halberd', weapontype='axe', slottype='two-handed')), 'axes')
        self.assertEqual(kind_of(dict(name='steel helmet', slottype='head')), 'helmets')
        self.assertEqual(kind_of(dict(name='dragon shield', weapontype='shield')), 'shields')
        self.assertEqual(kind_of(dict(name='life ring', slottype='ring')), 'rings')
        self.assertEqual(kind_of(dict(name='scarf', slottype='necklace')), 'amulets')
        self.assertIsNone(kind_of(dict(name='leather boots', slottype='feet')))

    def test_values(self):
        halberd = dict(weapontype='axe', slottype='two-handed', attack='35', defense='14')
        self.assertEqual(weapon(1, halberd, {}, {}), dict(attack=35, defense=14, twoHanded=True))
        arrow = dict(weapontype='ammunition', ammotype='arrow', attack='10', poisondamagecycles='50')
        self.assertEqual(weapon(1, arrow, {}, {}), dict(attack=10, twoHanded=False, ammoFor='bow', poison=50))


class Jewelry(unittest.TestCase):
    def test_ring_uses_the_worn_item(self):
        items = {2: dict(slottype='ring', duration='450', healthgain='1', healthticks='1000', managain='4', manaticks='3000')}
        self.assertEqual(jewelry(1, dict(slottype='ring', transformequipto='2'), items),
                         dict(effects=['+1 health every second', '+4 mana every 3 seconds'], wearMinutes=7.5))

    def test_amulet(self):
        self.assertEqual(jewelry(1, dict(slottype='necklace', charges='5'), {}), dict(effects=[], charges=5))
        self.assertEqual(absorbs(dict(absorbpercentmagic='5', absorbpercentlifedrain='20')),
                         {'energy': 5, 'fire': 5, 'poison': 5, 'life drain': 20})


class Text(unittest.TestCase):
    def test_place(self):
        self.assertEqual(place(32370, 32239, 8), '1 tile east and 2 tiles north of Thais, 1 floor underground')
        self.assertEqual(place(32369, 32250, 7), '9 tiles south of Thais, on the ground floor')

    def test_shops(self):
        rows = shop_rows([(5, 'sam', 'Thais'), (9, 'alesar', 'Darashia')], False)
        self.assertEqual(rows, [dict(npc='Alesar', town='Darashia', price=9, quest='Green Djinn Quest'),
                                dict(npc='Sam', town='Thais', price=5)])


if __name__ == '__main__':
    unittest.main()
