import unittest
import xml.etree.ElementTree as ET

from monsters import ability, loot_rows, max_melee, over_time, slug


def ab(text):
    return ability(ET.fromstring(text), {3976: {'name': 'worm'}})


class Formulas(unittest.TestCase):
    def test_melee_uses_the_classic_formula(self):
        self.assertEqual(max_melee(55, 42), 135)  # (5*55 + 50) * 42 * 99 / 10000

    def test_totals_of_damage_over_time(self):
        self.assertEqual(over_time('poison', 450, 50), [50, 450])
        self.assertEqual(over_time('fire', 500, 200), [200, 500])   # 20 to 50 hits of 10
        self.assertEqual(over_time('energy', 70, 20), [25, 75])     # 1 to 3 hits of 25
        self.assertEqual(over_time('fire', 500, 5), [500, 500])     # minimum rounds to 0: always the maximum


class Abilities(unittest.TestCase):
    def test_wave_ball_and_area(self):
        a = ab('<attack name="fire" delay="9" min="-100" max="-160" length="8" spread="3"/>')
        self.assertEqual((a['min'], a['max'], a['shape']), (100, 160, dict(type='wave', size=8)))
        self.assertEqual(ab('<attack name="fire" delay="9" min="-1" max="-2" length="8" spread="0"/>')['shape']['type'], 'beam')
        self.assertEqual(ab('<attack name="fire" delay="9" min="-1" max="-2" radius="4" target="1"/>')['shape']['type'], 'ball')
        self.assertEqual(ab('<attack name="fire" delay="9" min="-1" max="-2" radius="4" target="0"/>')['shape']['type'], 'around')

    def test_slowdown_stops_at_100_percent(self):
        a = ab('<attack name="speed" delay="4" duration="20000" speed="-90" speedvariation="20"/>')
        self.assertEqual((a['kind'], a['min'], a['max'], a['seconds']), ('paralyze', -100, -70, 20))

    def test_melee_training(self):
        a = ab('<attack name="melee" skillfactor="1100" skillnextlevel="100" skilladdcount="2" skill="71" attack="56"/>')
        self.assertEqual((a['max'], a['training']), (224, dict(hits=100, max=230)))
        self.assertNotIn('training', ab('<attack name="melee" skillnextlevel="0" skilladdcount="0" skill="71" attack="56"/>'))

    def test_unknown_attack_is_an_error(self):
        with self.assertRaises(ValueError):
            ab('<attack name="laser" delay="4"/>')


class Loot(unittest.TestCase):
    def test_amount_price_and_order(self):
        node = ET.fromstring('<monster><loot><item id="1" countmax="5" chance="100"/><item id="2" countmax="60" chance="50000"/></loot></monster>')
        rows = loot_rows(node, {1: {'name': 'sword'}, 2: {'name': 'arrow'}}, {2}, {1: [(85, 'sam', 'Thais'), (80, 'al', 'Venore')]})
        self.assertEqual(rows, [dict(id=2, name='arrow', max=60, chance=50.0),
                                dict(id=1, name='sword', max=1, chance=0.1, price=85, buyers=['Sam (Thais)'])])


class Slug(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slug("Ab'Dendriel  Elf"), 'abdendriel-elf')


if __name__ == '__main__':
    unittest.main()
