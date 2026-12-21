// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#include "otpch.h"

#include "npctest.h"

#include "game.h"
#include "npc.h"
#include "player.h"
#include "vocation.h"

#include <algorithm>
#include <deque>
#include <filesystem>
#include <fstream>

extern Game g_game;
extern Vocations g_vocations;

namespace {

// Where the test NPC and player stand. No map is loaded in test mode, so the
// spot only has to put the player within the NPC's 3x3 talk range.
const Position NPC_POSITION(1000, 1000, 7);
const Position PLAYER_POSITION(1001, 1000, 7);

struct Command {
	std::string file;
	int line = 0;
	std::string name;     // npc, player, say, expect, silent
	std::string argument; // the rest of the line
};

struct TestCase {
	std::string file;
	int line = 0;
	std::string name;
	std::vector<Command> commands;
};

std::string trim(const std::string& text)
{
	const auto first = text.find_first_not_of(" \t\r");
	if (first == std::string::npos) {
		return std::string();
	}
	const auto last = text.find_last_not_of(" \t\r");
	return text.substr(first, last - first + 1);
}

// Removes one pair of surrounding double quotes, if there is one.
std::string unquote(const std::string& text)
{
	if (text.size() >= 2 && text.front() == '"' && text.back() == '"') {
		return text.substr(1, text.size() - 2);
	}
	return text;
}

// Splits key=value pairs; a value may be in double quotes to hold spaces.
bool splitPairs(const std::string& text, std::vector<std::pair<std::string, std::string>>& pairs, std::string& error)
{
	size_t i = 0;
	while (i < text.size()) {
		while (i < text.size() && (text[i] == ' ' || text[i] == '\t')) {
			++i;
		}
		if (i >= text.size()) {
			break;
		}

		const size_t equals = text.find('=', i);
		if (equals == std::string::npos) {
			error = "expected key=value, got \"" + text.substr(i) + "\"";
			return false;
		}
		std::string key = asLowerCaseString(text.substr(i, equals - i));

		std::string value;
		i = equals + 1;
		if (i < text.size() && text[i] == '"') {
			const size_t close = text.find('"', i + 1);
			if (close == std::string::npos) {
				error = "missing closing quote after " + key + "=";
				return false;
			}
			value = text.substr(i + 1, close - i - 1);
			i = close + 1;
		} else {
			const size_t end = text.find_first_of(" \t", i);
			value = text.substr(i, end == std::string::npos ? std::string::npos : end - i);
			i = end == std::string::npos ? text.size() : end;
		}

		pairs.emplace_back(std::move(key), std::move(value));
	}
	return true;
}

bool parseFile(const std::string& path, std::vector<Command>& header, std::vector<TestCase>& cases, std::string& error)
{
	std::ifstream in(path);
	if (!in.is_open()) {
		error = path + ": cannot open file";
		return false;
	}

	static const std::vector<std::string> knownCommands = {"test", "npc", "player", "say", "expect", "silent"};

	std::string raw;
	int lineNumber = 0;
	while (std::getline(in, raw)) {
		++lineNumber;
		const std::string line = trim(raw);
		if (line.empty() || line.front() == '#') {
			continue;
		}

		const size_t space = line.find_first_of(" \t");
		Command command;
		command.file = path;
		command.line = lineNumber;
		command.name = asLowerCaseString(line.substr(0, space));
		command.argument = space == std::string::npos ? std::string() : trim(line.substr(space + 1));

		if (std::find(knownCommands.begin(), knownCommands.end(), command.name) == knownCommands.end()) {
			error = path + ":" + std::to_string(lineNumber) + ": unknown command \"" + command.name + "\"";
			return false;
		}

		if (command.name == "test") {
			TestCase testCase;
			testCase.file = path;
			testCase.line = lineNumber;
			testCase.name = unquote(command.argument);
			cases.push_back(std::move(testCase));
			continue;
		}

		if (cases.empty()) {
			if (command.name != "npc" && command.name != "player") {
				error = path + ":" + std::to_string(lineNumber) + ": \"" + command.name + "\" must be inside a test";
				return false;
			}
			header.push_back(std::move(command));
		} else {
			cases.back().commands.push_back(std::move(command));
		}
	}
	return true;
}

std::string where(const Command& command)
{
	return command.file + ":" + std::to_string(command.line);
}

} // namespace

// Friend of Creature, Npc and Player, so it can place them without a map and
// set what a test needs (level, magic level, ...) without a database.
class NpcTester
{
	public:
		~NpcTester() {
			Npc::sayHook = nullptr;
			releaseNpc();
			releasePlayer();
		}

		// Returns true if the test passed. Prints the reason if it did not.
		bool run(const std::vector<Command>& header, const TestCase& testCase) {
			replies.clear();
			releaseNpc();
			releasePlayer();

			Npc::sayHook = [this](Npc* speaker, const std::string& text) {
				if (speaker == npc) {
					replies.push_back(text);
				}
			};

			player = new Player(nullptr);
			player->incrementReferenceCounter();
			player->setID();
			player->setName("Tester");
			player->setGroup(g_game.groups.getGroup(1));
			player->setVocation(VOCATION_NONE);
			player->position = PLAYER_POSITION;

			std::string error;
			for (const Command& command : header) {
				if (!apply(command, error)) {
					return fail(testCase, command, error);
				}
			}

			for (const Command& command : testCase.commands) {
				if (!apply(command, error)) {
					return fail(testCase, command, error);
				}
			}
			return true;
		}

	private:
		bool fail(const TestCase& testCase, const Command& command, const std::string& error) {
			std::cout << "FAIL " << testCase.name << " (" << where(command) << ")" << std::endl;
			std::cout << "     " << error << std::endl;
			return false;
		}

		bool apply(const Command& command, std::string& error) {
			if (command.name == "npc") {
				return createNpc(unquote(command.argument), error);
			} else if (command.name == "player") {
				return setPlayer(command.argument, error);
			} else if (command.name == "say") {
				return say(unquote(command.argument), error);
			} else if (command.name == "expect") {
				return expect(unquote(command.argument), error);
			} else if (command.name == "silent") {
				if (!replies.empty()) {
					error = "expected no NPC reply, got \"" + replies.front() + "\"";
					return false;
				}
				return true;
			}
			error = "unknown command \"" + command.name + "\"";
			return false;
		}

		bool createNpc(const std::string& name, std::string& error) {
			releaseNpc();
			npc = Npc::createNpc(name);
			if (!npc) {
				error = "cannot load NPC \"" + name + "\" (data/npc/" + asLowerCaseString(name) + ".xml)";
				return false;
			}
			if (!npc->npcBehavior) {
				error = "NPC \"" + name + "\" has no behavior file";
				releaseNpc();
				return false;
			}
			npc->incrementReferenceCounter();
			npc->setID();
			npc->position = NPC_POSITION;
			npc->masterPos = NPC_POSITION;
			return true;
		}

		bool setPlayer(const std::string& argument, std::string& error) {
			std::vector<std::pair<std::string, std::string>> pairs;
			if (!splitPairs(argument, pairs, error)) {
				return false;
			}

			for (const auto& [key, value] : pairs) {
				try {
					if (key == "name") {
						player->setName(value);
					} else if (key == "vocation") {
						int32_t vocationId = g_vocations.getVocationId(value);
						if (vocationId == -1) {
							vocationId = std::stoi(value);
						}
						if (!player->setVocation(static_cast<uint16_t>(vocationId))) {
							error = "unknown vocation \"" + value + "\"";
							return false;
						}
					} else if (key == "level") {
						player->level = static_cast<uint32_t>(std::stoul(value));
					} else if (key == "maglevel") {
						player->magLevel = static_cast<uint32_t>(std::stoul(value));
					} else if (key == "premium") {
						player->premiumEndsAt = booleanString(value) ? time(nullptr) + 86400 : 0;
					} else if (key == "sex") {
						const std::string sex = asLowerCaseString(value);
						if (sex == "male") {
							player->sex = PLAYERSEX_MALE;
						} else if (sex == "female") {
							player->sex = PLAYERSEX_FEMALE;
						} else {
							error = "sex must be male or female, got \"" + value + "\"";
							return false;
						}
					} else if (key == "gold") {
						if (!setGold(std::stoull(value), error)) {
							return false;
						}
					} else if (key == "knows") {
						player->learnInstantSpell(value);
					} else {
						error = "unknown player setting \"" + key + "\"";
						return false;
					}
				} catch (const std::exception&) {
					error = "bad number for " + key + ": \"" + value + "\"";
					return false;
				}
			}
			return true;
		}

		// Replaces the player's money with coins in the hand and ammo slots.
		// No backpack is needed: getMoney and removeMoney read every slot.
		bool setGold(uint64_t gold, std::string& error) {
			static const slots_t slots[] = {CONST_SLOT_LEFT, CONST_SLOT_RIGHT, CONST_SLOT_AMMO};
			for (slots_t slot : slots) {
				if (Item* item = player->inventory[slot]) {
					player->inventory[slot] = nullptr;
					item->setParent(nullptr);
					item->decrementReferenceCounter();
				}
			}

			const uint64_t crystal = gold / 10000;
			const uint64_t platinum = (gold % 10000) / 100;
			const uint64_t coins = gold % 100;
			if (crystal > 100) {
				error = "gold is limited to 1009999 in a test";
				return false;
			}

			const std::pair<uint16_t, uint64_t> stacks[] = {
				{ITEM_CRYSTAL_COIN, crystal}, {ITEM_PLATINUM_COIN, platinum}, {ITEM_GOLD_COIN, coins},
			};
			size_t slotIndex = 0;
			for (const auto& [itemId, count] : stacks) {
				if (count == 0) {
					continue;
				}
				Item* item = Item::CreateItem(itemId, static_cast<uint16_t>(count));
				if (!item) {
					error = "cannot create coin item " + std::to_string(itemId);
					return false;
				}
				player->internalAddThing(slots[slotIndex++], item);
			}
			return true;
		}

		bool say(const std::string& text, std::string& error) {
			if (!npc) {
				error = "no NPC: add an \"npc <name>\" line before the first say";
				return false;
			}

			// Replies the test did not check belong to the last line said.
			replies.clear();
			npc->reactionLockTime = 0;
			npc->onCreatureSay(player, TALKTYPE_SAY, text);
			runToDo();
			return true;
		}

		bool expect(const std::string& text, std::string& error) {
			if (replies.empty()) {
				error = "expected NPC reply containing \"" + text + "\", got no reply";
				return false;
			}

			const std::string reply = replies.front();
			replies.pop_front();
			if (reply.find(text) == std::string::npos) {
				error = "expected NPC reply containing \"" + text + "\", got \"" + reply + "\"";
				return false;
			}
			return true;
		}

		// Runs the NPC's queued actions at once instead of on the scheduler,
		// skipping the waits between lines. Walk steps are dropped: there is
		// no map to walk on.
		void runToDo() {
			for (int round = 0; round < 100 && npc->currentToDo < npc->totalToDo; ++round) {
				std::vector<ToDoEntry> entries(npc->toDoEntries.begin() + npc->currentToDo, npc->toDoEntries.end());
				npc->clearToDo();
				for (const ToDoEntry& entry : entries) {
					if ((entry.type == TODO_ACTION || entry.type == TODO_USEEX) && entry.function) {
						npc->reactionLockTime = 0;
						entry.function();
					}
				}
			}
			npc->clearToDo();
		}

		void releaseNpc() {
			if (npc) {
				npc->clearToDo();
				npc->decrementReferenceCounter();
				npc = nullptr;
			}
		}

		void releasePlayer() {
			if (player) {
				player->decrementReferenceCounter();
				player = nullptr;
			}
		}

		Npc* npc = nullptr;
		Player* player = nullptr;
		std::deque<std::string> replies;
};

int runNpcTests(const std::vector<std::string>& paths)
{
	std::vector<std::string> files;
	for (const std::string& path : paths) {
		std::error_code ec;
		if (std::filesystem::is_directory(path, ec)) {
			std::vector<std::string> found;
			for (const auto& entry : std::filesystem::directory_iterator(path, ec)) {
				if (entry.is_regular_file() && entry.path().extension() == ".test") {
					found.push_back(entry.path().string());
				}
			}
			std::sort(found.begin(), found.end());
			files.insert(files.end(), found.begin(), found.end());
		} else if (std::filesystem::is_regular_file(path, ec)) {
			files.push_back(path);
		} else {
			std::cout << "> ERROR: NPC test path not found: " << path << std::endl;
			return -1;
		}
	}

	if (files.empty()) {
		std::cout << "> ERROR: no .test files found" << std::endl;
		return -1;
	}

	int passed = 0;
	int failed = 0;
	NpcTester tester;
	for (const std::string& file : files) {
		std::vector<Command> header;
		std::vector<TestCase> cases;
		std::string error;
		if (!parseFile(file, header, cases, error)) {
			std::cout << "> ERROR: " << error << std::endl;
			return -1;
		}

		for (const TestCase& testCase : cases) {
			if (tester.run(header, testCase)) {
				std::cout << "ok   " << testCase.name << std::endl;
				++passed;
			} else {
				++failed;
			}
		}
	}

	std::cout << std::endl << ">> NPC tests: " << passed << " passed, " << failed << " failed" << std::endl;
	return failed;
}
