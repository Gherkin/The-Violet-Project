"""Read the conversation scripts of the NPCs in gameserver/data/npc/behavior.

Follows ScriptReader and NpcBehavior of the server. A script is a list of lines:

  Topic=2,"yes",CountMoney>=Price -> "Here you are.", DeleteMoney, Create(Type), Topic=0

A value is a number, a text, a name such as ('price',), a call such as ('count', 2148),
%1 as ('said', 1), or an operation such as ('*', 5, ('said', 1)).
"""
import re
from dataclasses import dataclass, field

from loot_value import DATA

FOLDER = DATA / 'npc/behavior'
SITUATIONS = ('address', 'busy', 'vanish')
# These only choose the line for one mode, so they do not count for the priority.
MODES = ('levelrules', 'magiclevelrules')
FLAGS = ('sorcerer', 'knight', 'paladin', 'druid', 'premium', 'pvpenforced', 'female', 'male', 'pzblock', 'promoted') + MODES
CALLS = {'spellknown': 1, 'spelllevel': 1, 'spellmagiclevel': 1, 'questvalue': 1, 'count': 1, 'random': 2}
ASSIGN = ('topic', 'price', 'amount', 'data', 'type', 'string', 'hp')
ACTIONS = {'idle': 0, 'nop': 0, 'queue': 0, 'createmoney': 0, 'deletemoney': 0, 'promote': 0,
           'withdraw': 1, 'deposit': 1, 'bless': 1, 'effectme': 1, 'effectopp': 1, 'create': 1, 'delete': 1,
           'teachspell': 1, 'town': 1, 'profession': 1, 'experience': 1, 'summon': 1,
           'burning': 2, 'setquestvalue': 2, 'poison': 2, 'teleport': 3, 'createcontainer': 3}
TOKEN = re.compile(r'''[ \t\r\n]+|\#[^\r\n]*|(?P<word>[A-Za-z]+)|(?P<number>\d+)|"(?P<text>(?:\\.|[^"\\])*)"|(?P<sign>->|>=|<>|.)''', re.S)


@dataclass
class Line:
    source: str  # the file, for lines of an included one
    situation: str = ''
    says: list = field(default_factory=list)  # the words that the player must say, in this order
    needs: list = field(default_factory=list)  # flags as text, and comparisons as (operator, left, right)
    actions: list = field(default_factory=list)  # (name, value, ...), a text that the NPC says is ('say', text)
    priority: int = 0  # the server uses the first line that fits, highest priority first

    def get(self, name):
        """The last value that is given to a variable such as topic, or None."""
        return next((a[1] for a in reversed(self.actions) if a[0] == name), None)

    def does(self, name):
        return [a[1:] for a in self.actions if a[0] == name]

    @property
    def topic(self):
        """The topic that the line belongs to, or None."""
        return next((n[2] for n in self.needs if n[:2] == ('=', ('topic',))), None)


def text_of(raw):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', '"': '"'}.get(m[1], '\\'), raw, flags=re.S)


def tokens(name, files):
    """(kind, value, file) of a script and the files that it includes."""
    raw = files[name.lower()].read_text('latin-1')
    found = TOKEN.finditer(raw)
    for m in found:
        if not m.lastgroup: continue
        if m['sign'] == '@':
            include = next(found)
            yield from tokens(include['text'], files)
        elif m.lastgroup == 'text': yield 'text', text_of(m['text']), name
        elif m.lastgroup == 'number': yield 'number', int(m['number']), name
        elif m.lastgroup == 'word': yield 'word', m['word'].lower(), name
        else: yield 'sign', m['sign'], name


class Parser:
    def __init__(self, name, files):
        self.name, self.tokens, self.at = name, list(tokens(name, files)), 0

    def peek(self): return self.tokens[self.at][:2] if self.at < len(self.tokens) else ('end', None)

    def next(self):
        token = self.peek()
        self.at += 1
        return token

    def skip(self, sign):
        if self.peek() != ('sign', sign): return False
        self.at += 1
        return True

    def expect(self, sign):
        if not self.skip(sign): raise ValueError(f'{self.name}: "{sign}" expected at {self.tokens[max(0, self.at - 8):self.at + 3]}')

    def arguments(self, count):
        out = []
        self.expect('(')
        for i in range(count):
            if i: self.expect(',')
            out.append(self.value())
        self.expect(')')
        return out

    def single(self):
        kind, value = self.next()
        if kind in ('number', 'text'): return value
        if (kind, value) == ('sign', '%'): return 'said', self.next()[1]
        if kind != 'word': raise ValueError(f'{self.name}: a value is expected at {self.tokens[max(0, self.at - 8):self.at + 3]}')
        return (value, *self.arguments(CALLS[value])) if value in CALLS else (value,)

    def value(self):
        """readFactor: first all *, then all + and -, from left to right."""
        out = self.single()
        for signs in ('*', '+-'):
            while self.peek()[0] == 'sign' and self.peek()[1] in signs:
                out = self.next()[1], out, self.single()
        return out

    def conditions(self, line):
        while self.peek() not in (('sign', '->'), ('end', None)):
            kind, value = self.peek()
            if self.skip(','): continue
            if self.skip('!'): self.first = True
            elif kind == 'text':
                self.next()
                line.says.append(value.lower())
                line.priority += 2
            elif kind == 'word' and value in SITUATIONS + FLAGS:
                self.next()
                if value in SITUATIONS: line.situation = value
                else: line.needs.append(value)
                line.priority += value not in MODES
                continue
            else:
                left = self.value()
                if isinstance(left, tuple) and left[0] == 'said' and self.peek()[1] in (',', '->'):
                    line.says.append(left)
                    line.priority += 1
                    continue
                sign = self.next()[1]
                if sign == '<' and self.skip('='): sign = '<='
                line.needs.append((sign, left, self.value()))
                line.priority += 2
                continue
            if kind == 'sign': line.priority += 1

    def actions(self, line, before):
        while True:
            kind, value = self.next()
            if (kind, value) == ('sign', '*'):
                line.actions += before.actions
                return
            if kind == 'text': line.actions.append(('say', value))
            elif kind == 'word' and value in ACTIONS and self.peek() != ('sign', '='):
                line.actions.append((value, *(self.arguments(ACTIONS[value]) if ACTIONS[value] else ())))
            elif kind == 'word' and value in ASSIGN:
                self.expect('=')
                line.actions.append((value, self.value()))
            else: raise ValueError(f'{self.name}: unknown action {value} at {self.tokens[max(0, self.at - 8):self.at + 3]}')
            if not self.skip(','): return

    def lines(self):
        if self.next() != ('word', 'behavior'): raise ValueError(f'{self.name}: "Behavior" expected')
        self.expect('=')
        self.expect('{')
        out = []
        while self.peek() not in (('sign', '}'), ('end', None)):
            line = Line(self.tokens[self.at][2].lower())
            self.first = False
            self.conditions(line)
            self.expect('->')
            self.actions(line, out[-1] if out else None)
            # As in loadBehaviour: "!" puts a line before the others.
            if self.first: line.priority += line.priority + 1
            out.append(line)
        return out


def read_script(name, folder=FOLDER):
    """The lines of a script, in the order of the file."""
    return Parser(name, {f.name.lower(): f for f in folder.iterdir() if f.is_file()}).lines()
