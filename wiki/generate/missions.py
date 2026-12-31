"""The missions of quests that start at an NPC, written by hand from the NPC files and scripts.

MISSIONS: quest -> [(title, what to do, [place, ...]), ...], in the order to do them. A place is one of:
  'gabel'                          an NPC
  1294                             a quest chest, by its action number
  ('Stone', (33305, 32861, 13))    something else
quests.py adds the routes and the dangers. It stops if an NPC or a chest does not exist, or if a chest of the quest is missing here.
"""

MISSIONS = {
    'Blue Djinn Quest': [
        ('Learn the greeting', "Ask Melchior in Ankrahmun for the word of greeting. It is DJANNI'HAH.", ['melchior']),
        ('Choose the side of the Marid', "Greet Umar with DJANNI'HAH and promise to be loyal to Gabel. After this the quest door behind him opens for you.", ['umar']),
        ("Bo'ques: the cookbook", "Ask Bo'ques about a recipe. He wants a cookbook of the dwarven kitchen. Maryza in Kazordoon sells it for 150 gp. You get 3 small sapphires for it.",
         ["bo'ques", 'maryza']),
        ("Fa'hradin: the spy report", "Ask Fa'hradin for work. His spy Rata'mari is a rat in Mal'ouquah, the fortress of the Efreet. Greet him with PIEDPIPER and ask for the report. "
         "He wants cheese for it. There is a side entrance that only opens for followers of the Marid. Bring the spyreport to Fa'hradin.", ["fa'hradin", "rata'mari"]),
        ("Gabel: the lamp", "Ask Gabel for a mission. Greet the Orc King in Ulderek's Rock, ask him about the lamp, and answer that it is for Malor. He calls his guards when you greet him for the first time. "
         "Then use the lamp in the bedroom of Malor, on top of Mal'ouquah, and report to Gabel.", ['gabel', 'the orc king', ("Malor's lamp", (33048, 32630, 1))]),
    ],
    'Green Djinn Quest': [
        ('Learn the greeting', "Ask Melchior in Ankrahmun for the word of greeting. It is DJANNI'HAH.", ['melchior']),
        ('Choose the side of the Efreet', "Greet Ubaid with DJANNI'HAH. Say no when he asks if you should leave, and promise to be loyal to Malor. After this the quest door behind him opens for you.", ['ubaid']),
        ("Baa'leal: the thief", "Greet Baa'leal with DJANNI'HAH the first time, or he burns you. Ask for a mission. The thief is Partos. Baa'leal sends you to Carlin, but Partos is in the prison of Thais. "
         "Talk to him about djinns, and tell Baa'leal his name. You get 6 platinum coins.", ["baa'leal", 'partos']),
        ('Alesar: the tear of Daraman', "Ask Alesar for a mission. Use the water basin in Ashta'daramai, the fortress of the Marid, to get the tear, and bring it to him. "
         "There is a side entrance that only opens for followers of the Efreet.",
         ['alesar', ('Water basin', (33109, 32529, 3))]),
        ('Malor: the lamp', "Ask Malor for a mission. Greet the Orc King in Ulderek's Rock, ask him about the lamp, and answer that it is for Malor. He calls his guards when you greet him for the first time. "
         "Then use the lamp in the bedroom of Gabel, on top of Ashta'daramai, and report to Malor.",
         ['malor', 'the orc king', ("Gabel's lamp", (33094, 32524, 1))]),
    ],
    'Ape City Quest': [
        ('Whisper moss', 'Ask Hairycles for a mission. Take whisper moss from the lair of the dworcs, south of Port Hope. The quest door there only opens during this mission.', ['hairycles', 1294]),
        ('Cough syrup', 'Buy cough syrup from Padreia in Carlin for 50 gp.', ['padreia']),
        ('The scroll', 'Take the old parchment from the village of the lizards, in the south-east. The quest door there only opens during this mission.', [1295]),
        ('The signs in the tomb', 'Step next to the stone with signs in a tomb east of Ankrahmun.', [('Stone with signs', (33305, 32861, 13))]),
        ('Hydra egg', 'Take the egg from the lair of the hydras, south-east of Banuta.', [1324]),
        ("Witches' cap", "Take the mushroom from the dungeon under Fibula. The quest door there only opens during this mission.", [1331]),
        ('The casks', 'Destroy three casks with red fluid under Banuta. You need a crowbar.', [('Casks', (32864, 32503, 9))]),
        ('Hair of Bong', 'Tell the Blind Prophet that Hairycles sent you. He brings you to the forbidden land. Take the hair there.', ['the blind prophet', 1298]),
        ('The serpent god', 'Hairycles gives you a hammer, the snake destroyer. Use it on the monument of the serpent god, in the deepest catacombs under Banuta.', [('Monument', (32858, 32526, 11))]),
    ],
    'Postman Quest': [
        ('Check the tours', 'Ask Kevin to become a member. Then travel in this order: with Captain Bluebear from Thais to Carlin, with Uzon to Edron, with Captain Seahorse to Venore, and with Brodrosch to Cormaya. '
         'These trips need a premium account.', ['kevin', 'captain bluebear', 'uzon', 'captain seahorse', 'brodrosch']),
        ('The jammed mailbox', 'Use a crowbar on the mailbox on the mountain of Folda.', [('Mailbox on Folda', (32013, 31562, 4))]),
        ('The bill', 'Bring the bill to David Brassacres. He is the strange fellow in Venore. Ask him about his hat until he tells who he is, and then give him the bill.', ['a strange fellow']),
        ('Bones', 'Bring 20 bones to Kevin. Then ask for advancement: you become a postman and get the hat.', []),
        ('A present for Dermot', 'Take the present behind the door in the post office, and bring it to Dermot on Fibula. Do not open it. The quest door only opens during this mission.', [1232, 'dermot']),
        ('New uniforms', 'Talk about the dress pattern or the uniforms with, in this order: Hugo in Venore, Kevin, Talphion in Kazordoon, Kevin, Queen Eloise in Carlin, Kevin, Noodles in Thais, Kevin, and Hugo. '
         'Noodles is the dog of the king. Tell him to SNIFF, name moldy cheese, a piece of fur or a bananaskin, and ask if he likes that, until he growls. Then report to Kevin.',
         ['hugo', 'talphion', 'queen eloise', 'noodles']),
        ('Measurements', "Ask for the measurements of six post officers. Dove wants grapes and Liane 12 arrows. Olrik wants to play dice for 5 gp until you win. Lokur does not know his: after asking him, ask Kroox.",
         ['benjamin', 'lokur', 'kroox', 'dove', 'liane', 'chrystal', 'olrik']),
        ('Waldo', 'Find the posthorn of Waldo in the tunnels under the troll mountain east of Thais, and bring it to Kevin. The quest door there only opens during this mission.', [1243]),
        ('Letters for Santa', 'Take the letterbag behind the door in the post office, and use it on the mailbox on the island Vega.', [1247, ('Mailbox on Vega', (31948, 31711, 6))]),
        ('A letter for Markwin', 'Bring the letter to King Markwin in Mintwallin. He calls his guards when you greet him for the first time.', ['markwin']),
    ],
    'Explorer Society Quest': [
        ('Join: the pickaxe', 'Ask Angus in Port Hope or Mortimer in Northport to join. They want the pickaxe of Uzgod in Kazordoon. Uzgod first wants his family brooch back, from the dwarven prison Dwacatra. '
         'The quest door there opens after you have talked with him about the pickaxe.', ['angus', 'mortimer', 'uzgod', 1326]),
        ('Butterfly hunt', 'Kill a purple, then a blue and then a red butterfly. Use the kit that you get on each fresh corpse. This and the next two missions are open at the same time.', []),
        ('Plant collection', "Use the botanist's container on a jungle bells plant, then a witches cauldron and then a giant jungle rose, in Tiquanda.", []),
        ('Ice delivery', 'Use the ice pick on the block of ice in the caves under Folda. Hurry: the ice melts.', [('Block of ice', (32133, 31688, 9))]),
        ('Lizard urn', 'Take the urn from under the temple of the lizards, in the south-east of Tiquanda. This and the next two missions are open after the first three.', [1328]),
        ('Beholder secrets', 'Take the wrinkled parchment from under the black pyramid, north-east of Darashia.', [1329]),
        ('Orc powder', "Take the strange powder from the training hill of the orcs, in the north-east of Ulderek's Rock.", [1330]),
        ('Elven poetry', "Take the book Songs of the Forest from Ab'Dendriel. This and the next two missions are open after the three before.", [1312]),
        ('Memory stone', 'Take a memory stone from the ruins in the north-west of Edron.', [1314]),
        ('Rune writings', 'Use the tracing paper on the stone with runes under Banuta.', [('Stone with runes', (32754, 32559, 9))]),
        ('Ectoplasm', 'Kill a ghost and use the container on its fresh corpse.', []),
        ('Spectral dress', 'Ask the Queen of the Banshees under the Ghostlands for a spectral dress. After that the quest door to the dress opens.', ['the queen of the banshee', 1319]),
        ('Astral portals', 'Ask in the other base for the research reports: Mortimer if you started this mission at Angus, and Angus if you started it at Mortimer. '
         'Then use the spectral stone on the carving in both bases. You get 6 orichalcum pearls.', [('Carving in Port Hope', (32665, 32736, 6)), ('Carving in Northport', (32497, 31622, 6))]),
    ],
    "Sam's Old Backpack Quest": [
        ('Bring the backpack', 'Bring the old and used backpack to Sam in Thais. Where to find the backpack is not known here.', ['sam']),
        ('Tell Kroox', 'Tell Kroox in Kazordoon that Sam sent you. After that the quest door in the mines opens for you.', ['kroox']),
        ('Take the armor', 'Take the dwarven armor from the mines.', [1290]),
    ],
    'White Raven Monastery Quest': [
        ('Get permission', 'Ask Costello about Fugio, and offer to look at the crypts. This opens a quest door in the monastery.', ['costello']),
        ('Find the diary', 'Take the monks diary and bring it to Costello.', [1207]),
        ('Other chests', 'These are not needed for the ankh.', [1221, 1225]),
    ],
    'Draconia Quest': [
        ('White mushroom', 'Take the white mushroom.', [1065]),
        ('An Old Dragonlord', 'Greet him while you have the mushroom with you. You get a dragonfetish.', ['an old dragonlord']),
        ('The chests', 'Open the chests in Draconia.', [1076, 1077, 1078]),
    ],
    'Blood Herb Quest': [
        ('Take the blood herb', '', [1153]),
        ('Bring it to Wyda', '', ['wyda']),
        ('Other chest', 'This is not needed for the reward of Wyda.', [1226]),
    ],
    'Goblin Temple Quest': [
        ('Take the pan', 'It is in a chest in the goblin temple. The other chest there is also yours.', [1026, 1025]),
        ('Bring it to Billy', '', ['billy']),
    ],
    'Pick Quest': [('Take the small axe', '', [1031]), ('Trade it with Al Dee', 'Ask him for a pick.', ['al dee'])],
    'Present Quest': [('Take the present', '', [1020]), ('Bring it to Seymour', '', ['seymour'])],
    'Short Sword Quest': [('Take the book', 'It is the notebook that Amber lost.', [1018]), ('Bring it to Amber', 'Ask her about the notebook.', ['amber'])],
    'Studded Legs Quest': [('Take the honey flower', '', [1027]), ("Bring it to Lee'Delle", '', ["lee'delle"])],
    'Studded Shield Quest': [('Take a banana', 'One of the two places is enough.', [1017]), ('Bring it to Willie', '', ['willie'])],
    # This quest has no name, so it is listed by its NPC.
    'Chester Kahs': [
        ('Get a magic crystal', 'The item is called life crystal. Monks and dark monks drop it, for example.', []),
        ('Hear the plan of Gamel', 'Ask Gamel in Thais about the magic crystal, and say yes. You need the crystal with you: without it he poisons you. He keeps none of it, and tells you to bring it to the priest Lugri '
         'for a deathcurse on the king.', ['gamel']),
        ('Tell Chester Kahs', 'Tell him that Gamel is a rebel. When he asks about the plans, use the words magic crystal, Lugri and deathcurse in one sentence. Then give him the crystal. If you refuse, he burns you.', ['chester kahs']),
    ],
}

# The djinns of the other side have a side entrance with a quest door for you. The value of this storage number tells your side.
DJINNS = 278
SIDES = {'Blue Djinn Quest': 2, 'Green Djinn Quest': 3}

# What a quest door asks for: (storage number, value) -> text. The value is -1 for a door that closes after the quest. None: it is always open.
DOORS = {
    (4, 1): 'it opens after the seal of sacrifice of the Banshee Quest',
    (5, 1): 'it opens after the hidden seal of the Banshee Quest',
    (6, 1): 'it opens after the plague seal of the Banshee Quest',
    (7, 1): 'it opens after the seal of demonrage of the Banshee Quest',
    (9, 1): 'it opens after the seal of the true path of the Banshee Quest',
    (10, 1): 'it opens after the seal of logic of the Banshee Quest',
    (11, 1): 'it opens after the kiss of the Queen of the Banshees. She gives it after the six seals',
    (64, 1): 'it opens after Costello has asked you to look at the crypts',
    (203, -1): 'it only opens if you have not finished this quest yet',
    (205, -1): None,  # banshee_quest_exit.lua should close it, but stores the value in the wrong place
    (231, 1): 'it only opens while you have to bring the present to Dermot, for Kevin',
    (242, 1): 'it opens after Kevin has asked you to find Waldo',
    (244, 1): 'it only opens while you have to bring the letters to Santa, for Kevin',
    (256, 1): 'nothing in the server files opens this door',
    (258, 1): 'it opens after you use the lever with the magician hats. It works by chance. Most tries fail, and each of those burns you for 200 health',
    (259, 5): 'it opens after you have played the instruments in the right order: drum, panpipe, mandolin, lyre, horn',
    (278, 2): 'it only opens for followers of the Marid. Choose their side at Umar',
    (278, 3): 'it only opens for followers of the Efreet. Choose their side at Ubaid',
    (284, 1): 'it opens after the Orc King has given you the lamp',
    (289, 2): 'it opens after Sam has sent you to Kroox, and Kroox has given permission',
    (293, 1): 'it only opens while Hairycles waits for the whisper moss',
    (293, 5): 'it only opens while Hairycles waits for the scroll',
    (293, 11): "it only opens while Hairycles waits for the witches' cap",
    (293, 13): 'it only opens during the mission with the casks',
    (293, 17): 'it only opens during the last mission of Hairycles',
    (308, 1): 'it only opens during the mission Lizard urn of the Explorer Society',
    (309, 1): 'it only opens during the mission Beholder secrets of the Explorer Society',
    (310, 1): 'it only opens during the mission Orc powder of the Explorer Society',
    (311, 1): 'it only opens during the mission Elven poetry of the Explorer Society',
    (313, 1): 'it only opens during the mission Memory stone of the Explorer Society',
    (320, 5): 'it only opens during the mission Astral portals of the Explorer Society',
    (325, 2): 'it only opens after Uzgod has asked you for his brooch, and before you bring it',
    (327, 1): 'it opens after you have asked the Queen of the Banshees for a spectral dress',
}
