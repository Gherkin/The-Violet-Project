import json, tempfile, unittest
from pathlib import Path

from npc_quests import DONE, QUESTS, STEPS, VALUES
from npcs import Npc, read_script

ITEMS = {
    2006: {'name': 'vial'}, 2376: {'name': 'sword'}, 2676: {'name': 'banana'}, 3976: {'name': 'worm'},
    2526: {'name': 'studded shield'}, 2088: {'name': 'silver key'},
}
SCRIPT = '''Behavior = {
ADDRESS,"hello$",! -> "Hello %N."
ADDRESS,"hi$",! -> *
ADDRESS,! -> Idle
BUSY,"hello$",! -> "Wait."
VANISH,! -> "Bye."
"bye" -> "Good bye.", Idle
"job" -> "I sell swords."
"sword" -> Type=2376, Amount=1, Price=85, "A sword for %P gold?", Topic=1
%1,1<%1,"sword" -> Type=2376, Amount=%1, Price=85*%1, "%A swords for %P gold?", Topic=1
"worm" -> Type=3976, Amount=6, Price=5, "%A worms for %P gold?", Topic=1
"mana","fluid" -> Type=2006, Data=10, Amount=1, Price=55, "Mana fluid for %P gold?", Topic=1
Topic=1,"yes",CountMoney>=Price -> "Here.", DeleteMoney, Create(Type)
Topic=1,"yes" -> "No money."
Topic=1 -> "Then not."
"vial" -> "Five gold for every vial?", Topic=2
Topic=2,"yes",Count(2006)>0 -> Amount=Count(2006), Price=Amount*5, "Here.", Delete(2006), CreateMoney
"banana" -> Type=2676, Amount=1, "Do you have a banana for me?", Topic=3
Topic=3,"yes",Count(Type)>=Amount -> "Take this.", Delete(Type), Create(2526)
Topic=3,"yes" -> "Liar."
"thais" -> Price=20, "To Thais for %P gold?", Topic=4
"thais",QuestValue(250)>2 -> Price=10, "To Thais for %P gold?", Topic=4
Topic=4,"yes",Premium,CountMoney>=Price -> "Go.", DeleteMoney, Teleport(32310,32210,6)
"job" -> "You never hear this."
"war",PvpEnforced -> "Nor this."
}
'''


def npc(script):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'test.npc').write_text(script, 'latin-1')
        return Npc(read_script('test.npc', Path(folder)), ITEMS)


class Script(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.npc = npc(SCRIPT)
        cls.talk = cls.npc.talk()

    def answers(self, word, blocks=None):
        return next(b['answers'] for b in blocks or self.talk['talk'] if word in b['say'])

    def test_sells(self):
        self.assertEqual(self.npc.goods('buy'), [
            {'id': 2376, 'name': 'sword', 'price': 85},
            {'id': 3976, 'name': 'worm', 'price': 5, 'amount': 6},
            {'id': 2006, 'name': 'vial of mana fluid', 'price': 55},
        ])

    def test_buys_all_that_you_have(self):
        self.assertEqual(self.npc.goods('sell'), [{'id': 2006, 'name': 'vial', 'price': 5}])

    def test_travel(self):
        thais = {'to': 'Thais', 'premium': True, 'x': 32310, 'y': 32210, 'z': 6}
        self.assertEqual(self.npc.travels(), [
            {**thais, 'price': 20}, {**thais, 'price': 10, 'if': ['you are grand postman or higher in the post guild']}])

    def test_greeting(self):
        self.assertEqual(self.talk['greeting'], [{'say': ['hello', 'hi'], 'answers': [{'text': ['Hello [your name].']}]}])

    def test_gift(self):
        yes = self.answers('yes', self.answers('banana')[0]['replies'])
        self.assertEqual(yes, [
            {'if': ['you have a banana'], 'text': ['Take this.'], 'does': [{'text': 'Takes a banana'}, {'text': 'You get a studded shield'}]},
            {'text': ['Liar.']}])

    def test_leaves_out_what_nobody_can_hear(self):
        self.assertEqual(self.answers('job'), [{'text': ['I sell swords.']}])
        self.assertNotIn('Nor this.', json.dumps(self.talk))

    def test_shop_lines_are_only_in_the_tables(self):
        self.assertFalse(any('sword' in b['say'] for b in self.talk['talk']))
        self.assertEqual([(t['kind'], t['question']) for t in self.talk['trade']], [('buy', 'A sword for 85 gold?')])


class Quests(unittest.TestCase):
    def test_numbers_have_a_text(self):
        for name, quest in QUESTS.items():
            self.assertLessEqual(set(quest['numbers']) - STEPS.keys(), {301, 324}, name)
        self.assertLessEqual({*DONE, *VALUES}, STEPS.keys())


if __name__ == '__main__':
    unittest.main()
