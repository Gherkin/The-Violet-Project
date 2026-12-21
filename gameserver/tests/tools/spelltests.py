#!/usr/bin/env python3
"""Reference data checks and generated tests for the spell requirement switch.

Paths are relative to the gameserver folder, wherever the script is run from:

    python3 tests/tools/spelltests.py reference <saved tibia.com page>
        Rebuild tests/spells/classic_magic_levels.csv from a saved copy of
        the tibia.com spell list (the Nov 2005 snapshot, see the CSV header).

    python3 tests/tools/spelltests.py generate
        Write the generated .test files under tests/npc/generated/.

    python3 tests/tools/spelltests.py check
        Fail (exit 1) if a spell script's classicMagicLevel does not match
        the reference list, if a listed spell has no script or no value, if
        an NPC's magic level menu lists a spell at the wrong magic level, or
        if the generated .test files are not what "generate" would write.

The script only reads the spell scripts and NPC files as text. The tests it
writes are run by the server itself: tfs --npc-test=...
"""

import csv
import html
import io
import os
import re
import sys

SOURCE_URL = "https://web.archive.org/web/20051127005458/http://www.tibia.com/library/?subtopic=magic"
REFERENCE = os.path.join("tests", "spells", "classic_magic_levels.csv")
SPELL_DIR = os.path.join("data", "scripts", "spells")
NPC_DIR = os.path.join("data", "npc")
BEHAVIOR_DIR = os.path.join(NPC_DIR, "behavior")
GENERATED_DIR = os.path.join("tests", "npc", "generated")
# common/ runs in both spell modes, level/ and magiclevel/ in their own mode.
GENERATED_FOLDERS = ("common", "level", "magiclevel")

# Cancel messages from getReturnMessage (src/tools.cpp).
MSG_LEVEL = "Your level is too low."
MSG_MAGIC_LEVEL = "Your magic level is too low."

VOCATIONS = ["sorcerer", "druid", "paladin", "knight"]


def fail(message):
    print("ERROR: " + message, file=sys.stderr)
    sys.exit(2)


def squash_words(words):
    """Spell words without spaces, commas, quotes or parameters: "exura vita" -> "exuravita"."""
    words = re.sub(r"\[.*?\]|\".*?\"", "", words)
    return re.sub(r"[\s,]", "", words).lower()


# ---------------------------------------------------------------- reference


def reference_from_page(path):
    """Rows (name, words, maglevel) from the saved tibia.com spell list page."""
    with open(path, encoding="latin-1") as f:
        text = f.read()
    text = re.sub(r"(?is)<(script|style).*?</\1>", "", text)
    rows = []
    header_seen = False
    # The list is a table inside other tables: split at every <tr> so each
    # piece starts at its own row, then cut it at the row's end.
    for row in re.split(r"(?i)<tr[^>]*>", text)[1:]:
        row = re.split(r"(?i)</tr>", row)[0]
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?is)<t[dh].*?</t[dh]>", row)]
        cells = [" ".join(c.split()) for c in cells]
        if cells[:4] == ["Name", "Category", "Type", "Mag Lvl"]:
            header_seen = True
            continue
        if not header_seen or len(cells) < 7:
            continue
        match = re.match(r"^(.*?) \((.*)\)$", cells[0])
        if not match or not cells[3].isdigit():
            continue
        rows.append((match.group(1), match.group(2), int(cells[3])))
    if not rows:
        fail("no spell rows found in " + path)
    return rows


def write_reference(rows):
    out = io.StringIO()
    out.write("# Magic level each spell needed before Tibia 7.6 (column \"Mag Lvl\").\n")
    out.write("# Source: the official tibia.com spell list, Wayback Machine snapshot of 27 Nov 2005\n")
    out.write("# (page last changed 13 Sep 2005):\n")
    out.write("# " + SOURCE_URL + "\n")
    out.write("# Rebuild with: python3 tests/tools/spelltests.py reference <saved page>\n")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["name", "words", "maglevel"])
    for row in rows:
        writer.writerow(row)
    with open(REFERENCE, "w", encoding="utf-8", newline="") as f:
        f.write(out.getvalue())
    print("wrote %s (%d spells)" % (REFERENCE, len(rows)))


def read_reference():
    with open(REFERENCE, encoding="utf-8") as f:
        lines = [line for line in f if not line.startswith("#")]
    rows = []
    for row in csv.DictReader(lines):
        rows.append({"name": row["name"], "words": row["words"], "maglevel": int(row["maglevel"])})
    return rows


# ------------------------------------------------------------------ spells


def lua_string(text):
    match = re.match(r'\s*"((?:[^"\\]|\\.)*)"', text)
    return match.group(1) if match else None


def read_spells():
    """Instant spells from the spell scripts, keyed by name."""
    spells = {}
    for root, _, files in os.walk(SPELL_DIR):
        for file in sorted(files):
            if not file.endswith(".lua"):
                continue
            path = os.path.join(root, file)
            with open(path, encoding="utf-8") as f:
                source = f.read()
            # Each "local x = Spell(SPELL_INSTANT)" block runs up to "x:register()".
            for match in re.finditer(r"local (\w+) = Spell\(SPELL_INSTANT\)(.*?)\n\1:register\(\)", source, re.S):
                var, body = match.group(1), match.group(2)
                spell = {"file": path, "level": 0, "maglevel": 0, "classic": None, "vocations": [], "premium": False}
                for call, args in re.findall(r"^" + var + r":(\w+)\((.*)\)", body, re.M):
                    if call == "name":
                        spell["name"] = lua_string(args)
                    elif call == "words":
                        spell["words"] = lua_string(args)
                    elif call == "level":
                        spell["level"] = int(args)
                    elif call == "magicLevel":
                        spell["maglevel"] = int(args)
                    elif call == "classicMagicLevel":
                        spell["classic"] = int(args)
                    elif call == "vocation":
                        spell["vocations"] = re.findall(r'"([^"]+)"', args)
                    elif call == "isPremium":
                        spell["premium"] = args.strip() == "true"
                if "words" not in spell:
                    fail("%s: spell without words" % path)
                if "name" not in spell:
                    # The house spells have no name; the server finds them by their words.
                    spell["name"] = spell["words"]
                    spell["unnamed"] = True
                if spell["name"] in spells:
                    fail("%s: spell %s is defined twice" % (path, spell["name"]))
                spells[spell["name"]] = spell
    if not spells:
        fail("no instant spells found under " + SPELL_DIR)
    return spells


def check_reference(spells, reference):
    """Problems between the spell scripts and the reference list."""
    problems = []
    by_words = {squash_words(s["words"]): s for s in spells.values()}
    matched = set()
    for row in reference:
        spell = by_words.get(squash_words(row["words"]))
        if spell is None:
            problems.append("%s (%s): no spell script with these words" % (row["name"], row["words"]))
            continue
        matched.add(spell["name"])
        if spell["classic"] is None:
            problems.append("%s: %s has no spell:classicMagicLevel(...); the reference says %d"
                            % (row["name"], spell["file"], row["maglevel"]))
        elif spell["classic"] != row["maglevel"]:
            problems.append("%s: %s sets classicMagicLevel(%d); the reference says %d"
                            % (row["name"], spell["file"], spell["classic"], row["maglevel"]))
    for spell in spells.values():
        if spell["name"] not in matched and spell["classic"] is not None:
            problems.append("%s: %s sets classicMagicLevel(%d) but the spell is not in the reference list"
                            % (spell["name"], spell["file"], spell["classic"]))
    return problems


# --------------------------------------------------------------------- NPCs


def npc_names():
    """Map behaviour file name -> NPC name, from data/npc/*.xml."""
    names = {}
    for file in sorted(os.listdir(NPC_DIR)):
        if not file.endswith(".xml"):
            continue
        with open(os.path.join(NPC_DIR, file), encoding="utf-8", errors="replace") as f:
            text = f.read()
        behavior = re.search(r'behavior="([^"]+)"', text)
        name = re.search(r'<npc[^>]*\sname="([^"]+)"', text)
        if behavior and name:
            names[behavior.group(1)] = (name.group(1), file[:-4])
    return names


def parse_npc(path):
    """Spell offers and the "yes" answers of one spell-teacher NPC."""
    offers = []
    answers = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "->" not in stripped:
            continue
        left, right = [part.strip() for part in stripped.split("->", 1)]
        offer = re.match(r'String="([^"]+)",\s*Price=(\d+),\s*"([^"]*)",\s*Topic=(\d+)', right)
        if offer:
            tokens = re.findall(r'"[^"]*"|[^,\s]+', left)
            keywords = [t.strip('"') for t in tokens if t.startswith('"')]
            conditions = [t.lower() for t in tokens if not t.startswith('"')]
            for condition in conditions:
                if condition not in VOCATIONS + ["premium", "promoted"]:
                    fail("%s:%d: unknown condition %r in a spell offer" % (path, number, condition))
            offers.append({
                "line": number, "spell": offer.group(1), "price": int(offer.group(2)),
                "question": offer.group(3), "topic": int(offer.group(4)),
                "keywords": keywords, "conditions": conditions,
            })
            continue
        answer = re.match(r'Topic=(\d+),"yes"(.*)$', left)
        if answer:
            answers.setdefault(int(answer.group(1)), []).append(
                (number, answer.group(2).replace(" ", ""), right))
    return offers, answers


def parse_menus(path):
    """The spell menus of one NPC: mode -> topic -> asks, numbers and fallback."""
    menus = {"level": {}, "magiclevel": {}}
    modes = {"LevelRules": "level", "MagicLevelRules": "magiclevel"}
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    for line in lines:
        match = re.match(r'(.*),(LevelRules|MagicLevelRules)\s*->\s*"([^"]*)",\s*Topic=(\d+)', line.strip())
        if not match:
            continue
        left, text = match.group(1), match.group(3)
        menu = menus[modes[match.group(2)]].setdefault(
            int(match.group(4)), {"asks": [], "numbers": [], "fallback": None})
        number = re.match(r'Topic=\d+,"(\d+)\$"$', left)
        if number:
            menu["numbers"].append((int(number.group(1)), text))
        elif re.match(r"Topic=\d+$", left):
            menu["fallback"] = text
        elif '"spell"' in left:
            vocation = [v for v in VOCATIONS if v in left.lower().split(",")]
            menu["asks"].append((vocation[0], text))
    return menus


def check_menus(path, offers, menus, spells):
    """Problems in the magic level menus of one NPC."""
    names = {}
    for offer in offers:
        names[offer["spell"]] = offer["spell"]
        for shown in re.findall(r"'([^']+)'", offer["question"]):
            names.setdefault(shown, offer["spell"])
    problems = []
    if set(menus["level"]) != set(menus["magiclevel"]):
        problems.append("%s: the level and magic level menus use different topics" % path)
        return problems
    for topic, menu in menus["magiclevel"].items():
        listed = {}
        for mode in menus:
            listed[mode] = sorted(shown for _, text in menus[mode][topic]["numbers"]
                                  for shown in re.findall(r"'([^']+)'", text))
        if listed["level"] != listed["magiclevel"]:
            problems.append("%s: topic %d lists different spells in the two modes" % (path, topic))
        for number, text in menu["numbers"]:
            for shown in re.findall(r"'([^']+)'", text):
                if shown not in names:
                    problems.append("%s: the menu lists %s, which is not sold" % (path, shown))
                elif required(spells[names[shown]], "magiclevel")[1] != number:
                    problems.append("%s: %s is listed at magic level %d but needs %d"
                                    % (path, shown, number, required(spells[names[shown]], "magiclevel")[1]))
    return problems


def menu_tests(name, menus):
    """Ask for the menu, then say every number in it and one that is not in it."""
    out = []
    for topic, menu in sorted(menus.items()):
        if not menu["asks"] or not menu["numbers"] or menu["fallback"] is None:
            fail("%s: incomplete spell menu in topic %d" % (name, topic))
        for vocation, question in menu["asks"]:
            out += ["test %s lists spells by requirement (%s, topic %d)" % (name, vocation, topic),
                    "player vocation=%s premium=yes" % quote(vocation),
                    "say hi", "say spell", "expect " + quote(npc_text(question))]
            for number, text in menu["numbers"] + [(99, menu["fallback"])]:
                out += ["say %d" % number, "expect " + quote(npc_text(text))]
            out.append("")
    return out


def spell_answers(path, lines):
    """The five "yes" answers of a spell offer topic, by kind."""
    kinds = {
        "": "teach", ",SpellKnown(String)=1": "known", ",Level<SpellLevel(String)": "level",
        ",MagicLevel<SpellMagicLevel(String)": "maglevel", ",CountMoney<Price": "money",
    }
    answers = {}
    for number, condition, right in lines:
        kind = kinds.get(condition)
        if kind is None:
            fail("%s:%d: unknown \"yes\" answer condition %r in a spell topic" % (path, number, condition))
        if kind == "teach" and "TeachSpell(String)" not in right:
            fail("%s:%d: last \"yes\" answer does not teach the spell" % (path, number))
        text = re.search(r'"([^"]*)"', right)
        answers[kind] = text.group(1) if text else ""
    return answers


def npc_text(template, player_name="Tester", amount=None, price=None):
    """An NPC reply as the test player sees it, up to the first unknown % code."""
    text = template.replace("%N", player_name)
    if amount is not None:
        text = text.replace("%A", str(amount))
    if price is not None:
        text = text.replace("%P", str(price))
    cut = text.find("%")
    if cut != -1:
        text = text[:cut]
    return text.strip()


def quote(text):
    if '"' in text:
        fail("cannot quote text with a double quote: " + text)
    return '"' + text + '"'


# ---------------------------------------------------------------- generate


def required(spell, mode):
    """(level, magic level) a player needs for the spell in the given mode."""
    if mode == "magiclevel" and spell["classic"] is not None:
        return 0, spell["classic"]
    return spell["level"], spell["maglevel"]


def player_vocation(spell, conditions=()):
    for vocation in VOCATIONS:
        if vocation in conditions:
            return vocation
    if spell["vocations"]:
        return spell["vocations"][0].lower()
    return "none"


def cast_tests(spells, mode):
    out = ["# Generated by tests/tools/spelltests.py from the spell scripts. Do not edit.",
           "# Casting requirement checks with spellRequirementSystem = \"%s\"." % mode,
           "# Each spell: one step below each requirement is refused, the requirement itself is enough.",
           ""]
    for name in sorted(spells):
        spell = spells[name]
        level, maglevel = required(spell, mode)
        vocation = player_vocation(spell)
        base = "vocation=%s premium=yes knows=%s" % (quote(vocation), quote(name))
        classic = mode == "magiclevel" and spell["classic"] is not None
        rule = "magic level %d, no level" % maglevel if classic else "level %d, magic level %d" % (level, maglevel)

        if level > 0:
            out += ["test cast %s: level %d is too low (%s)" % (name, level - 1, rule),
                    "player %s level=%d maglevel=%d" % (base, level - 1, maglevel),
                    "cast " + quote(name), "expectcast " + quote(MSG_LEVEL), ""]
        if maglevel > 0:
            out += ["test cast %s: magic level %d is too low (%s)" % (name, maglevel - 1, rule),
                    "player %s level=%d maglevel=%d" % (base, max(level, 1), maglevel - 1),
                    "cast " + quote(name), "expectcast " + quote(MSG_MAGIC_LEVEL), ""]
        if classic and maglevel > 0:
            out += ["test cast %s: a high level does not replace magic level %d" % (name, maglevel),
                    "player %s level=1000 maglevel=%d" % (base, maglevel - 1),
                    "cast " + quote(name), "expectcast " + quote(MSG_MAGIC_LEVEL), ""]
        if classic and spell["level"] > 1:
            out += ["test cast %s: level 1 is enough with magic level %d (normally level %d)"
                    % (name, maglevel, spell["level"]),
                    "player %s level=1 maglevel=%d" % (base, maglevel),
                    "cast " + quote(name), "expectcast ok", ""]
        out += ["test cast %s: allowed at the requirement (%s)" % (name, rule),
                "player %s level=%d maglevel=%d" % (base, max(level, 1), maglevel),
                "cast " + quote(name), "expectcast ok", ""]
    return "\n".join(out)


def npc_tests(path, npc, offers, answers, menus, spells, mode):
    name, xml = npc
    out = ["# Generated by tests/tools/spelltests.py from data/npc/behavior and the spell scripts. Do not edit.",
           "# Spell sales by %s with spellRequirementSystem = \"%s\"." % (name, mode),
           "",
           "npc " + name,
           ""]
    for offer in offers:
        spell = spells.get(offer["spell"])
        if spell is None:
            fail("%s sells %r, which is not an instant spell" % (name, offer["spell"]))
        topic = spell_answers(path, answers.get(offer["topic"], []))
        if set(topic) != {"known", "level", "maglevel", "money", "teach"}:
            fail("%s: topic %d does not have all five \"yes\" answers" % (name, offer["topic"]))

        level, maglevel = required(spell, mode)
        vocation = player_vocation(spell, offer["conditions"])
        base = "vocation=%s premium=yes" % quote(vocation)
        if "promoted" in offer["conditions"]:
            base += " promoted=yes"
        price = offer["price"]
        say = " ".join(offer["keywords"])
        question = npc_text(offer["question"], price=price)
        title = "%s sells %s (line %d)" % (name, offer["spell"], offer["line"])

        def dialogue(player, reply):
            return ["player %s" % player, "say hi", "say " + quote(say), "expect " + quote(question),
                    "say yes", "expect " + quote(reply), ""]

        if level > 0:
            out += ["test %s: refused at level %d" % (title, level - 1)]
            out += dialogue("%s level=%d maglevel=%d gold=%d" % (base, level - 1, maglevel, price),
                            npc_text(topic["level"], amount=level))
        if maglevel > 0:
            out += ["test %s: refused at magic level %d" % (title, maglevel - 1)]
            out += dialogue("%s level=%d maglevel=%d gold=%d" % (base, max(level, 1), maglevel - 1, price),
                            npc_text(topic["maglevel"], amount=maglevel))
        out += ["test %s: refused with %d gold" % (title, price - 1)]
        out += dialogue("%s level=%d maglevel=%d gold=%d" % (base, max(level, 1), maglevel, price - 1),
                        npc_text(topic["money"]))
        out += ["test %s: taught at level %d, magic level %d" % (title, max(level, 1), maglevel)]
        out += dialogue("%s level=%d maglevel=%d gold=%d" % (base, max(level, 1), maglevel, price),
                        npc_text(topic["teach"]))
    out += menu_tests(name, menus[mode])
    return "\n".join(out)


def value_tests(spells, reference):
    """Lua checks that the server loaded the reference value for every spell."""
    by_words = {squash_words(s["words"]): s for s in spells.values()}
    expected = {name: -1 for name in spells}
    for row in reference:
        spell = by_words.get(squash_words(row["words"]))
        if spell is not None:
            expected[spell["name"]] = row["maglevel"]
    out = ["# Generated by tests/tools/spelltests.py from tests/spells/classic_magic_levels.csv. Do not edit.",
           "# The old magic level the server loaded for each instant spell (-1 = none).",
           ""]
    for name in sorted(expected):
        value = expected[name]
        out += ["test loaded old magic level of %s is %d" % (name, value),
                "lua local spell = Spell(%s) return spell ~= nil and spell:classicMagicLevel() == %d, "
                "spell and tostring(spell:classicMagicLevel()) or \"no spell\"" % (quote(name), value),
                ""]
    return "\n".join(out)


def generated_files():
    """Map path -> content of every generated .test file."""
    spells = read_spells()
    names = npc_names()
    files = {os.path.join(GENERATED_DIR, "common", "classic_values.test"):
             value_tests(spells, read_reference()) + "\n"}
    for mode in ("level", "magiclevel"):
        files[os.path.join(GENERATED_DIR, mode, "cast.test")] = cast_tests(spells, mode) + "\n"
    teachers = 0
    problems = []
    for behavior in sorted(os.listdir(BEHAVIOR_DIR)):
        if not behavior.endswith(".npc"):
            continue
        source = os.path.join(BEHAVIOR_DIR, behavior)
        offers, answers = parse_npc(source)
        if not offers:
            continue
        if behavior not in names:
            fail("no data/npc/*.xml uses behavior=\"%s\"" % behavior)
        teachers += 1
        npc = names[behavior]
        menus = parse_menus(source)
        problems += check_menus(source, offers, menus, spells)
        for mode in ("level", "magiclevel"):
            path = os.path.join(GENERATED_DIR, mode, "teacher_%s.test" % npc[1])
            files[path] = npc_tests(source, npc, offers, answers, menus, spells, mode) + "\n"
    return files, teachers, problems


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("reference", "generate", "check"):
        print(__doc__)
        return 2

    command = sys.argv[1]
    page = os.path.abspath(sys.argv[2]) if command == "reference" and len(sys.argv) == 3 else None
    # All paths are relative to the gameserver folder, two levels up from here.
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if not os.path.isdir(SPELL_DIR):
        fail("cannot find " + SPELL_DIR)

    if command == "reference":
        if page is None:
            fail("usage: spelltests.py reference <saved page>")
        write_reference(reference_from_page(page))
        return 0

    files, teachers, menu_problems = generated_files()
    if command == "generate":
        for mode in GENERATED_FOLDERS:
            folder = os.path.join(GENERATED_DIR, mode)
            os.makedirs(folder, exist_ok=True)
            for old in os.listdir(folder):
                if old.endswith(".test") and os.path.join(folder, old) not in files:
                    os.remove(os.path.join(folder, old))
        for path, content in sorted(files.items()):
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(content)
        print("wrote %d files for %d spell-teacher NPCs" % (len(files), teachers))
        return 0

    problems = check_reference(read_spells(), read_reference()) + menu_problems
    for mode in GENERATED_FOLDERS:
        folder = os.path.join(GENERATED_DIR, mode)
        present = {os.path.join(folder, f) for f in os.listdir(folder)} if os.path.isdir(folder) else set()
        for path in sorted(present - set(files)):
            problems.append("%s: not written by generate; run: python3 tests/tools/spelltests.py generate" % path)
    for path, content in sorted(files.items()):
        try:
            with open(path, encoding="utf-8") as f:
                current = f.read()
        except FileNotFoundError:
            current = None
        if current != content:
            problems.append("%s: out of date; run: python3 tests/tools/spelltests.py generate" % path)
    for problem in problems:
        print("FAIL " + problem)
    reference = read_reference()
    print(">> spell reference: %d spells in the list, %d spell-teacher NPCs, %d problems"
          % (len(reference), teachers, len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
