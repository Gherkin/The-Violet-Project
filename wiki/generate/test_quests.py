import unittest

from quests import at_once, groups, kind, line, near_parts, rewards, summons, ways

LUA = '''local chests = {
	[1100] = {
		storageValue = 100,
		item = {id = 1987, count = 1}, -- a bag
		content = {
			{id = 1955, count = 1, text = "a } {id = 5}"}, -- a book
			{id = 2687, count = 20}, -- a cookie
			{id = 2089, keynumber = 3801}, -- a copper key
			{id = 2687, count = 7}, -- a cookie
		},
	},
	[1101] = {
		storageValue = 101,
		item = {id = 1987, count = 1}, -- a bag
	},
}
local bagQuest = {
	storageValue = 203,
	item = {id = 1955, count = 1}, -- a book
}
'''
ITEMS = {1987: dict(name='bag'), 1955: dict(name='book'), 2687: dict(name='cookie'), 2089: dict(name='copper key')}


class Quests(unittest.TestCase):
    def test_rewards(self):
        book = dict(id=1955, name='book', amount=1)
        self.assertEqual(rewards(ITEMS, LUA), {
            1100: [book, dict(id=2687, name='cookie', amount=27), dict(id=2089, name='copper key', amount=1, key=3801)],
            1101: [dict(id=1987, name='bag', amount=1)],
            'bagQuest': [book]})

    def test_groups(self):
        chest = lambda action, x, z=7, name=None: dict(action=action, position=(x, 100, z), name=name)
        numbers = lambda *chests: [[c['action'] for c in g] for g in groups(chests)]
        self.assertEqual(numbers(chest(1, 100), chest(2, 120), chest(3, 110)), [[1, 2, 3]])  # 3 is between the others
        self.assertEqual(numbers(chest(1, 100), chest(2, 113)), [[1], [2]])
        self.assertEqual(numbers(chest(1, 100), chest(2, 100, z=8)), [[1], [2]])
        self.assertEqual(numbers(chest(1, 100, name='a'), chest(2, 120, name='a'), chest(3, 101)), [[1, 2], [3]])

    def test_ways(self):
        walk = [(100, y, 7) for y in range(100, 59, -1)] + [(x, 60, 7) for x in range(101, 126)]
        self.assertEqual(ways(walk), '40 tiles north, then 25 tiles east')
        self.assertEqual(ways([(100, 100, 7), (101, 101, 7)]), '1 tile southeast')
        self.assertEqual(ways([(100, 100, 7)]), '')

    def test_line(self):
        self.assertEqual(line([(1, 1, 7), (2, 1, 7), (3, 1, 7), (4, 2, 7), (5, 3, 7)]), '1,1 3,1 5,3')
        self.assertEqual(line([(1, 1, 7)]), '1,1')

    def test_kind(self):
        place = lambda **step: dict(steps=[dict(line='1,1', **step)])
        self.assertEqual(kind([place(how='Go up the stairs'), place(needs=[dict(text='Level door: you need level 30')])]), 'chest')
        self.assertEqual(kind([place(), place(needs=[dict(text='Quest door: it is open')])]), 'puzzle')
        self.assertEqual(kind([place(how='Use a lever or switch (goblin cave)')]), 'puzzle')
        self.assertEqual(kind([place(), {}]), 'puzzle')  # no route

    def test_summons(self):
        self.assertEqual(summons(['"hi" -> Summon("Orc"),Summon("Orc"),Summon("Slime")', '"yes" -> Summon("Orc")']), {'orc': 2, 'slime': 1})

    def test_near_parts(self):
        leg = [(x, 100, 7) for x in range(100, 141)]
        self.assertEqual(near_parts(leg, [('demon', (120, 106, 7), 1)]), ['112,100 128,100'])
        self.assertEqual(near_parts(leg, [('demon', (92, 100, 7), 1), ('demon', (140, 100, 7), 1)]), ['100,100', '132,100 140,100'])
        self.assertEqual(near_parts(leg, [('demon', (120, 107, 7), 1), ('demon', (120, 100, 8), 1)]), [])

    def test_at_once(self):
        spawns = [('demon', (100, 100, 7), 2), ('demon', (108, 106, 7), 1), ('demon', (109, 100, 7), 4), ('rat', (100, 100, 8), 1)]
        self.assertEqual(at_once([(100, 100, 7)], spawns), {'demon': (3, (100, 100, 7))})
        self.assertEqual(at_once([(100, 100, 7), (104, 100, 7)], spawns), {'demon': (7, (104, 100, 7))})
        self.assertEqual(at_once([], spawns), {})


if __name__ == '__main__':
    unittest.main()
