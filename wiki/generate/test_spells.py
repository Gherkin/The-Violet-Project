import unittest

from spells import calls, effect, exhaust, parse_offers, vocations

SHAPES = {'AREA_SQUARE1X1': [[1, 1, 1], [1, 3, 1], [1, 1, 1]]}


class Spells(unittest.TestCase):
    def test_calls(self):
        text = 'spell:mana(20)\nspell:classicMagicLevel(3) -- magic level before Tibia 7.6\nspell:words("ex,ori, vis")\nrune:mana(5)\nspell:register()'
        self.assertEqual(calls('spell', text), dict(mana='20', classicMagicLevel='3', words='"ex,ori, vis"', register=''))

    def test_vocations(self):
        self.assertEqual(vocations(['Knight', 'Elite knight', 'Elder Druid']), ['Elder Druid', 'Knight'])

    def test_exhaust(self):
        self.assertEqual(exhaust(dict(isAggressive='true', cooldown='1000')), 1)
        self.assertEqual(exhaust({}), 2)
        self.assertEqual(exhaust(dict(isAggressive='false')), 1)
        self.assertEqual(exhaust(dict(cooldownSpellTime='false')), 0)

    def test_offers(self):
        lines = ['"force","strike",Druid -> String="Force Strike", Price=600, "Buy it, Knight?", Topic=1', '"force","strike",Sorcerer -> *',
                 '"force","strike" -> "Only for sorcerers and druids."', '"other" -> *',
                 'knight,premium,promoted,"challenge" -> String="Challenge", Price=2000, "?", Topic=1']
        self.assertEqual(parse_offers(lines), {'Force Strike': [(600, ['Druid'], False), (600, ['Sorcerer'], False)],
                                               'Challenge': [(2000, ['Knight'], True)]})


class Effects(unittest.TestCase):
    def test_damage(self):
        text = '''combat:setParameter(COMBAT_PARAM_TYPE, COMBAT_FIREDAMAGE)
combat:setArea(createCombatArea(AREA_SQUARE1X1))
	return player:computeDamage(50, 15, true)'''
        self.assertEqual(effect(text, SHAPES, []), dict(
            power=dict(kind='damage', min=35, max=65, element='fire', atLeast=100), area=SHAPES['AREA_SQUARE1X1']))

    def test_skill_damage(self):
        text = 'combat:setParameter(COMBAT_PARAM_TYPE, COMBAT_PHYSICALDAMAGE)\n	return player:computeSkillDamage(80, 20, skill, false, true)'
        self.assertEqual(effect(text, {}, [])['power'], dict(kind='damage', min=60, max=100, element='physical', atMost=100, timesLevel=25))

    def test_condition_uses_only_the_lowest_value(self):
        text = 'local condition = Condition(CONDITION_POISON)\n	local cycles = -creature:computeDamage(70, 20, true)'
        self.assertEqual(effect(text, {}, [])['power'], dict(kind='over time', min=50, max=50, element='poison', atLeast=100))

    def test_time(self):
        text = 'Condition(CONDITION_LIGHT)\ncondition:setParameter(CONDITION_PARAM_LIGHT_LEVEL, 7)\ncondition:setParameter(CONDITION_PARAM_TICKS, (11 * 60 + 35) * 1000)'
        self.assertEqual(effect(text, {}, []), dict(light=dict(level=7, seconds=695)))


if __name__ == '__main__':
    unittest.main()
