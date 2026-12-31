"""The quests that NPCs take part in. Written by hand, from the scripts of the NPCs and from data/scripts.

The names are those of the quest pages, see QUEST_NAMES in items.py. Some small quests have no page, and their names only
describe them. "page" is for a page with another name.
npcs.py stops if a script uses a quest number that is not in STEPS, or if an NPC changes
one and has no text in QUESTS.
"""

# Quest number (a storage value of the player) -> what it keeps track of.
STEPS = {
    1: 'the secret of mathemagics', 2: 'the colour that you told the Riddler',
    4: 'the seal of sacrifice', 5: 'the hidden seal', 6: 'the plague seal', 7: 'the seal of demonrage',
    9: 'the seal of the true path', 10: 'the seal of logic', 11: 'the kiss of the banshee queen', 12: 'kisses',
    44: 'the phoenix',
    62: 'the passage to the Isle of the Kings', 63: 'the catacombs', 64: 'the permission to enter the catacombs',
    66: 'the mushrooms for the old dragonlord',
    101: 'the wisdom of solitude', 102: 'the spark of the phoenix', 103: 'the fire of the suns',
    104: 'the spiritual shielding', 105: 'the embrace of Tibia', 199: 'the blessing of the earth',
    211: 'the hints about the demonbunny', 212: 'the test of the Riddler',
    218: 'meeting the Orc King', 219: "Fugio's diary", 220: 'trespassing in the abbey', 222: 'meeting Markwin',
    224: 'the forgotten loot in the stables',
    227: 'checking the passages', 228: 'the jammed mailbox', 229: 'the bill for David Brassacres', 230: 'the bones',
    231: 'the present for Dermot', 232: 'taking the present', 233: 'the new uniforms', 234: 'the measurements',
    235: "Lokur's measurements", 236: "Benjamin's measurements", 237: "Kroox's answer", 238: "Dove's measurements",
    239: "Liane's measurements", 240: "Olrik's measurements", 241: "Chrystal's measurements",
    242: 'the search for Waldo', 243: "Waldo's posthorn", 244: 'the letters for Santa Claus',
    245: 'the letter for Markwin', 246: 'returning the posthorn', 248: 'the last mission of the post guild',
    249: 'the rank that you have earned', 250: 'your rank in the post guild', 251: 'the smell that Noodles hates',
    270: 'the mark of the cobra',
    278: 'the djinns', 279: 'buying the cookbook', 280: 'the cookbook', 281: 'the spy report',
    282: "the cheese for Rata'mari", 283: "the lamp in Malor's chambers", 284: 'the lamp of the Orc King',
    285: "meeting Baa'leal", 286: 'the thief of the supplies', 287: 'the Tear of Daraman', 288: "the lamp in Gabel's chambers",
    289: "Sam's old backpack",
    293: 'helping the apes', 294: 'the whisper moss', 295: 'the lizard scroll', 296: 'the signs in the tomb',
    297: 'the casks', 298: 'the hair of the holy ape', 299: 'the monument of the serpent god',
    300: 'your rank in the Explorer Society', 302: "Ratha's skull", 303: 'the giant smith hammer', 304: 'the butterfly hunt',
    305: 'the plant collection', 306: 'the ice delivery', 307: 'the ice from Folda', 308: 'the lizard urn',
    309: 'the beholder secrets', 310: 'the orc powder', 311: 'the elven poetry', 312: 'the real copy of the elven poetry',
    313: 'the memory stone', 314: 'the memory stone from Edron', 315: 'the rune writings', 316: 'the copy from Banuta',
    317: 'the ectoplasm', 318: 'the spectral dress', 319: 'the dress from the banshee queen', 320: 'the astral travel',
    321: 'charging the first portal', 322: 'charging the second portal', 323: 'the portals',
    325: 'the pickaxe', 326: "Uzgod's brooch", 327: 'the permission to take the dress',
    333: 'the free wand or rod',
}
# These have a name for each step.
VALUES = {
    278: {1: 'you know the djinn word of greeting', 2: 'you have joined the Marid', 3: 'you have joined the Efreet'},
}
# These are only yes or no.
DONE = {
    44: 'the phoenix smiles upon you',
    101: 'you have the wisdom of solitude', 102: 'you have the spark of the phoenix', 103: 'you have the fire of the suns',
    104: 'you have the spiritual shielding', 105: 'you have the embrace of Tibia', 199: 'you have the blessing of the earth',
    218: 'you have met the Orc King before', 220: 'you have trespassed in the abbey', 222: 'you have met Markwin before',
    224: 'you have found the forgotten loot in the stables', 270: 'you have the mark of the cobra',
    279: 'you have bought the cookbook', 302: "you have returned Ratha's skull", 303: 'you have brought the giant smith hammer',
    333: 'you have had the free wand or rod',
}
# The ranks in the post guild, from 1.
RANKS = ('assistant postofficer', 'postman', 'grand postman', 'grand postman for special operations', 'archpostman')

_GUILD = 'Asks for less money if your rank in the guild is high enough.'
_PRIEST = 'Tells you about the blessings, and which of them you have.'

# name -> about, npcs (what each one does), and others: the text for NPCs that only look at these numbers.
QUESTS = {
    'Explorer Society Quest': dict(
        about='Missions for the explorers in Port Hope and Northport. At the end you can travel between the two bases.',
        numbers=[*range(300, 327)],
        npcs={
            'Angus': 'Lets you join the Explorer Society, and gives you all of its missions. You can report to Mortimer too.',
            'Mortimer': 'Lets you join the Explorer Society, and gives you all of its missions. You can report to Angus too.',
            'Uzgod': 'Makes the pickaxe that you need to join. He wants his stolen brooch from the dwarven prison for it.',
            'Elvith': 'Tells you who bought his last copy of the elven poetry book.',
            'The Queen of the Banshee': 'Lets you take the spectral dress.',
        }),
    'Postman Quest': dict(
        about='Missions for the post guild. Members pay less for letters and parcels, and grand postmen pay less for most ships and carpets.',
        numbers=[*range(227, 247), 248, 249, 250, 251],
        npcs={
            'Kevin': 'Lets you join the post guild, gives you all of its missions, and promotes you.',
            'Captain Bluebear': 'His passage to Carlin is the first one that you have to check.',
            'Uzon': 'His flight to Edron is the second passage that you have to check.',
            'Captain Seahorse': 'His passage to Venore is the third one that you have to check.',
            'Brodrosch': 'His passage to Cormaya is the last one that you have to check.',
            'A Strange Fellow': 'He is the magician David Brassacres, and you have to give him the bill. Ask about his hat.',
            'Wally': 'Has a hint about how to find David Brassacres.',
            'Dermot': 'You bring him the present.',
            'Hugo': 'Makes the new uniforms, when you bring him the dress pattern.',
            'Talphion': 'Knows the technical details of the dress pattern.',
            'Queen Eloise': 'Knows the colours of the uniforms.',
            'Noodles': 'You find out which smell he hates.',
            'Benjamin': 'You need his measurements.',
            'Lokur': 'You need his measurements, but only Kroox knows them.',
            'Kroox': "Knows Lokur's measurements.",
            'Dove': 'You need her measurements. She wants grapes for them.',
            'Liane': 'You need her measurements. She wants 12 arrows for them.',
            'Chrystal': 'You need her measurements.',
            'Olrik': 'You need his measurements. He tells you if you win a game of dice for 5 gold.',
            'Markwin': 'You bring him the letter from his mother.',
        },
        others=_GUILD),
    'Blue Djinn Quest': dict(
        about="Help the Marid, the blue djinns, in their war. Then you can trade with Haroun and Nah'bob. You cannot join the Efreet after this.",
        numbers=[278, 279, 280, 281, 282, 283, 284],
        npcs={
            'Melchior': 'Teaches you the djinn word of greeting. You need it to join either side.',
            'Umar': 'Guards the gate of the Marid, and lets you join them.',
            "Bo'ques": 'Wants a dwarven cookbook. This is the first mission.',
            'Maryza': 'Sells the cookbook, but only one to each player.',
            "Fa'hradin": "Sends you to get the report of the spy in Mal'ouquah. This is the second mission.",
            "Rata'mari": 'Is the spy. He wants cheese for his report.',
            'Gabel': "Sends you to put the lamp in Malor's chambers. This is the last mission.",
            'The Orc King': 'Has the lamp. Tell him who you want to trap in it.',
            'Haroun': 'Trades with you after the last mission.',
            "Nah'bob": 'Trades with you after the last mission.',
            'Djema': 'Only talks to you after you have joined the Marid.',
        }),
    'Green Djinn Quest': dict(
        about='Help the Efreet, the green djinns, in their war. Then you can trade with Alesar and Yaman. You cannot join the Marid after this.',
        numbers=[278, 284, 285, 286, 287, 288],
        npcs={
            'Melchior': 'Teaches you the djinn word of greeting. You need it to join either side.',
            'Ubaid': 'Guards the gate of the Efreet, and lets you join them.',
            "Baa'leal": 'Sends you to find the thief of the supplies. This is the first mission. Greet him with the djinn word the first time, or he burns you.',
            'Partos': 'Is the thief.',
            'Alesar': 'Sends you to steal a Tear of Daraman from the Marid. This is the second mission. He trades with you after the last one.',
            'Malor': "Sends you to put the lamp in Gabel's chambers. This is the last mission.",
            'The Orc King': 'Has the lamp. Tell him who you want to trap in it.',
            'Yaman': 'Trades with you after the last mission.',
        }),
    'Ape City Quest': dict(
        about='Missions for the apes of Banuta. After some of them, Hairycles trades with you and heals you.',
        numbers=[*range(293, 300)],
        npcs={
            'Hairycles': 'Gives you all of the missions.',
            'Padreia': 'Sells the cough syrup that Hairycles needs.',
            'Ustan': 'Tells you where to buy the cough syrup.',
            'Brewster': 'Sends you to Ustan for the cough syrup.',
            'The Blind Prophet': 'Takes you to the forbidden land, where you find the hair of the holy ape.',
        }),
    'Paradox Tower Quest': dict(
        about='Answer the questions of the Riddler. You find the answers with other NPCs.',
        numbers=[1, 2, 211, 212],
        npcs={
            'Riddler': 'Asks the questions. After a wrong answer he sends you away, and you start again.',
            'A Prisoner': 'Teaches you the secret of mathemagics, the answer to the last question. Tell him the same colour as the Riddler.',
            'Oldrak': 'Has the first hint about the demonbunny. The hints only work in the right order.',
            'Zoltan': "Has the second hint. Ask about Crunor's Caress.",
            'Padreia': 'Has the third hint. Ask about the footnote.',
            'Lubo': 'Has the last hint. Ask about the stable.',
        }),
    'White Raven Monastery Quest': dict(
        about='Get the permission to visit the isle, and find out what is wrong in the catacombs under the abbey.',
        numbers=[62, 63, 64, 219, 220],
        npcs={
            'Costello': "Gives you the permission for the catacombs and for the passage. He gives you a blessed ankh for Fugio's diary, and he can forgive you if you trespass.",
            'Dalbrect': 'Sails you to the isle with the permission of the abbot. It is cheaper if you give him his family brooch.',
            'Captain Jack': 'Sails you back from the isle.',
        }),
    'Banshee Quest': dict(
        about='Pass six seals, and the banshee queen gives you her kiss.',
        numbers=[4, 5, 6, 7, 9, 10, 11, 12],
        npcs={'The Queen of the Banshee': 'Asks about the seals in order, and then takes you to her reward with a kiss.'}),
    'Blessings': dict(
        about='Five blessings from priests in different places. You lose them when you die.',
        numbers=[44, 101, 102, 103, 104, 105, 199],
        npcs={
            'Eremo': 'Gives you the wisdom of solitude.',
            'Kawill': 'Gives you the blessing of the earth. You need it before Pydar gives you the spark of the phoenix.',
            'Pydar': 'Gives you the spark of the phoenix. It is cheaper with a phoenix egg, if the phoenix smiles upon you.',
            'Edala': 'Gives you the fire of the suns.',
            'Norf': 'Gives you the spiritual shielding.',
            'Humphrey': 'Gives you the embrace of Tibia.',
        },
        others=_PRIEST),
    "Sam's Old Backpack Quest": dict(
        about='Find the backpack that Sam lost, for a dwarven armor.',
        numbers=[289],
        npcs={
            'Sam': 'Wants his old backpack.',
            'Kroox': 'Lets you take the dwarven armor from the mines, after you have been to Sam. Tell him that Sam sent you.',
        }),
    'Free wand or rod': dict(
        about='Each sorcerer gets one wand of vortex for free, and each druid one snakebite rod.',
        numbers=[333], npcs={}, others='Gives you the free one. You get it only once, from one NPC.'),
    'Rebellion against the king': dict(
        page='npc-chester-kahs',
        about='Gamel plans to curse the king. You can help him, or tell Chester Kahs about it.',
        numbers=[],
        npcs={
            'Gamel': "Wants you to bring a magic crystal to Lugri, for a curse on the king. He only trusts you if you know who sent you: Berfasmur.",
            'Lugri': "Takes the crystal, if you know the password 'death to noodles'. He burns you for it.",
            'Chester Kahs': 'Gives you a life ring for the crystal if you tell him everything. Later you can trade the ring for a healing.',
            'Frodo': 'Knows the name of the one-eyed stranger.',
        }),
    'Draconia Quest': dict(
        about='The old dragonlord has pain, and wants mushrooms.',
        numbers=[66],
        npcs={'An Old Dragonlord': 'Gives you a dragonfetish if you have a white mushroom with you when you greet it. It works only once.'}),
    'Cobra of Ankrahmun': dict(
        about='A cobra guards the way to a tomb.',
        numbers=[270],
        npcs={'Cobra': 'Takes you into the tomb if you have its mark and are very badly poisoned.'}),
    'Doublet Quest': dict(
        about='An adventurer forgot something in the stables of Rookgaard.',
        numbers=[224],
        npcs={'Tom': 'Tells you where it is when you sell him a dead rat or rabbit.'}),
    'Five adventurers': dict(
        about='Adrenius does not believe in the book of Netlios about five adventurers.',
        numbers=[],
        npcs={'Adrenius': 'Gives you a key if you know the name, age, fate and travel time of all five. He wants 500 gold first.'}),
    'Potion of regained vision': dict(
        about='Nemal is blind and wants to see again.',
        numbers=[],
        npcs={'Nemal': 'Gives you a key if you bring the ingredients and know the cooking time and the magic words.'}),
    'Deal with Morrin': dict(
        about='Hagor once made a deal with a man called Morrin.',
        numbers=[],
        npcs={'Hagor': 'Gives you key 4022 for a roll. Ask about Morrin.'}),
    'Key to the crypt': dict(
        about='Skjaar guards the crypt of his master.',
        numbers=[],
        npcs={'Skjaar': 'Gives you the key if you answer three questions about his master. He wants 1,000 gold first.'}),
    'Key from the prisoner': dict(
        about='The mad prisoner in Mintwallin has a key.',
        numbers=[],
        npcs={'A Prisoner': 'Gives you the key for 7 apples, after you say the secret code.'}),
    'Deeper Fibula Quest': dict(
        about='There are two ways to get the key to the dungeon under Fibula.',
        numbers=[],
        npcs={
            'Dermot': 'Sells the key for 2,000 gold.',
            'Simon the Beggar': 'Sells a stolen copy for 800 gold in total, if you give him money when he asks for it.',
        }),
    'Key to the hellgate': dict(
        about='The elves keep the hellgate locked.', numbers=[],
        npcs={'Elathriel': 'Sells the key for 5,000 gold.'}),
    'Key to the elven mines': dict(
        about='The elves keep their mines locked.', numbers=[],
        npcs={'Shirith': 'Sells the key for 50 gold.'}),
    'Blood Herb Quest': dict(
        about='Wyda needs a blood herb.', numbers=[],
        npcs={'Wyda': 'Gives you a witchesbroom for a blood herb.'}),
    'Short Sword Quest': dict(
        about='Amber lost a notebook on the shore of Rookgaard.', numbers=[],
        npcs={'Amber': 'Gives you a short sword for the notebook. For a salmon, you learn an orcish word.'}),
    'Pick Quest': dict(
        about='Picks are rare on Rookgaard.', numbers=[],
        npcs={'Al Dee': 'Trades a pick for a small axe.'}),
    'Goblin Temple Quest': dict(
        about='Billy needs a pan.', numbers=[],
        npcs={'Billy': 'Gives you an antidote rune for a pan.'}),
    'Studded Shield Quest': dict(
        about='Willie wants to bake a banana pie.', numbers=[],
        npcs={'Willie': 'Gives you a studded shield for a banana.'}),
    'Studded Legs Quest': dict(
        about="Honey flowers are the favourites of Lee'Delle.", numbers=[],
        npcs={"Lee'Delle": 'Gives you studded legs for a honey flower.'}),
    'Present Quest': dict(
        about='Seymour wants to send a present to the king.', numbers=[],
        npcs={'Seymour': 'Gives you a legion helmet for a present box.'}),
}
