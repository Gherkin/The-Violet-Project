// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#include "otpch.h"

#include "npctest.h"

#include "configmanager.h"
#include "container.h"
#include "game.h"
#include "luascript.h"
#include "monster.h"
#include "npc.h"
#include "party.h"
#include "player.h"
#include "spells.h"
#include "vocation.h"

#include <algorithm>
#include <chrono>
#include <deque>
#include <filesystem>
#include <fstream>
#include <memory>
#include <set>
#include <sstream>
#include <thread>

extern ConfigManager g_config;
extern Game g_game;
extern LuaEnvironment g_luaEnvironment;
extern Spells* g_spells;
extern Vocations g_vocations;

namespace {

// Where the test NPC and player stand. No map is loaded in test mode, so the
// spot only has to put the player within the NPC's 3x3 talk range.
const Position NPC_POSITION(1000, 1000, 7);
const Position PLAYER_POSITION(1001, 1000, 7);

struct Command {
	std::string file;
	int line = 0;
	std::string name;     // npc, player, say, expect, silent, ...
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

	static const std::vector<std::string> knownCommands = {
		"test", "npc", "player", "config", "say", "expect", "silent", "cast", "expectcast", "lua", "luafile",
		"party", "otherplayer", "monster", "damage", "wait", "expectactive", "expectshared",
		"corpse", "loot", "kill",
	};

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
			if (command.name != "npc" && command.name != "player" && command.name != "config") {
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

// Splits text into words; a word may be in double quotes to hold spaces.
bool splitWords(const std::string& text, std::vector<std::string>& words, std::string& error)
{
	size_t i = 0;
	while ((i = text.find_first_not_of(" \t", i)) != std::string::npos) {
		const bool quoted = text[i] == '"';
		if (quoted) {
			++i;
		}
		const size_t end = quoted ? text.find('"', i) : text.find_first_of(" \t", i);
		if (quoted && end == std::string::npos) {
			error = "missing closing quote";
			return false;
		}
		words.push_back(text.substr(i, end == std::string::npos ? std::string::npos : end - i));
		if (end == std::string::npos) {
			break;
		}
		i = end + 1;
	}
	return true;
}

// Reads a whole number from 0 to 1000000000.
bool parseNumber(const std::string& text, int32_t& number)
{
	if (text.empty() || text.size() > 10 || text.find_first_not_of("0123456789") != std::string::npos) {
		return false;
	}
	const int64_t value = std::stoll(text);
	if (value > 1000000000) {
		return false;
	}
	number = static_cast<int32_t>(value);
	return true;
}

std::string where(const Command& command)
{
	return command.file + ":" + std::to_string(command.line);
}

} // namespace

// Friend of Monster, Npc and Player, so it can place them without a map and
// set what a test needs (level, magic level, ...) without a database.
class NpcTester
{
	public:
		NpcTester() {
			// The values from config.lua; a "config" line changes them for one test only.
			for (const auto& [name, key] : configKeys()) {
				loadedConfig[key] = g_config.getBoolean(key);
			}
			for (const auto& [name, key] : numberConfigKeys()) {
				loadedNumberConfig[key] = g_config.getNumber(key);
			}
		}

		~NpcTester() {
			Npc::sayHook = nullptr;
			Player::cancelMessageHook = nullptr;
			releaseNpc();
			releaseOthers();
			releasePlayer();
			restoreConfig();
		}

		// Returns true if the test passed. Prints the reason if it did not.
		bool run(const std::vector<Command>& header, const TestCase& testCase) {
			replies.clear();
			castResult.clear();
			releaseNpc();
			releaseOthers();
			releasePlayer();
			restoreConfig();

			Npc::sayHook = [this](Npc* speaker, const std::string& text) {
				if (speaker == npc) {
					replies.push_back(text);
				}
			};
			Player::cancelMessageHook = [this](const Player* target, ReturnValue message) {
				if (target == player && lastCancel == RETURNVALUE_NOERROR) {
					lastCancel = message;
				}
			};

			player = createPlayer("Tester");
			lootMonster = std::make_unique<MonsterType>();
			lootMonster->name = "loot test monster";
			lootMonster->info.lookcorpse = 2881; // dead dragon, 15 slots
			raidLoot.clear();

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
			} else if (command.name == "config") {
				return setConfig(command.argument, error);
			} else if (command.name == "cast") {
				return cast(unquote(command.argument), error);
			} else if (command.name == "expectcast") {
				return expectCast(unquote(command.argument), error);
			} else if (command.name == "lua") {
				return runLua(command.argument, "=" + where(command), error);
			} else if (command.name == "luafile") {
				const std::string path = unquote(command.argument);
				std::ifstream in(path);
				if (!in.is_open()) {
					error = "cannot open Lua file " + path;
					return false;
				}
				std::stringstream code;
				code << in.rdbuf();
				return runLua(code.str(), "@" + path, error);
			}

			std::vector<std::string> words;
			if (!splitWords(command.argument, words, error)) {
				return false;
			}
			if (command.name == "party") {
				return createParty(words, error);
			} else if (command.name == "otherplayer") {
				return createOtherPlayer(words, error);
			} else if (command.name == "monster") {
				return createMonster(words, error);
			} else if (command.name == "damage") {
				return damage(words, error);
			} else if (command.name == "wait") {
				return wait(words, error);
			} else if (command.name == "expectactive") {
				return expectActive(words, error);
			} else if (command.name == "expectshared") {
				return expectShared(words, error);
			} else if (command.name == "corpse") {
				return setCorpse(words, error);
			} else if (command.name == "loot") {
				return addLoot(words, error);
			} else if (command.name == "kill") {
				return kill(words, error);
			}
			error = "unknown command \"" + command.name + "\"";
			return false;
		}

		// The boolean config values a test may change with "config <name> <true|false>".
		static const std::vector<std::pair<std::string, ConfigManager::boolean_config_t>>& configKeys() {
			static const std::vector<std::pair<std::string, ConfigManager::boolean_config_t>> keys = {
				{"needlearnspells", ConfigManager::NEED_LEARN_SPELLS},
				{"nospellrequirements", ConfigManager::NO_SPELL_REQUIREMENTS},
				{"changecoinsonuse", ConfigManager::CHANGE_COINS_ON_USE},
				{"monstersspawnwithloot", ConfigManager::MONSTERS_SPAWN_WITH_LOOT},
			};
			return keys;
		}

		// The number config values a test may change with "config <name> <number>".
		static const std::vector<std::pair<std::string, ConfigManager::integer_config_t>>& numberConfigKeys() {
			static const std::vector<std::pair<std::string, ConfigManager::integer_config_t>> keys = {
				{"pzlocked", ConfigManager::PZ_LOCKED},
				{"rateloot", ConfigManager::RATE_LOOT},
			};
			return keys;
		}

		bool setConfig(const std::string& argument, std::string& error) {
			const size_t space = argument.find_first_of(" \t");
			if (space == std::string::npos) {
				error = "config needs a name and a value";
				return false;
			}
			const std::string name = asLowerCaseString(argument.substr(0, space));
			const std::string value = trim(argument.substr(space + 1));
			for (const auto& [keyName, key] : configKeys()) {
				if (keyName == name) {
					g_config.setBoolean(key, booleanString(value));
					return true;
				}
			}
			for (const auto& [keyName, key] : numberConfigKeys()) {
				if (keyName == name) {
					int32_t number;
					if (!parseNumber(value, number)) {
						error = "bad number for config " + name + ": \"" + value + "\"";
						return false;
					}
					g_config.setNumber(key, number);
					return true;
				}
			}
			error = "config \"" + name + "\" cannot be set in a test";
			return false;
		}

		void restoreConfig() {
			for (const auto& [key, value] : loadedConfig) {
				g_config.setBoolean(key, value);
			}
			for (const auto& [key, value] : loadedNumberConfig) {
				g_config.setNumber(key, value);
			}
		}

		// Runs the real requirement check of an instant spell (vocation,
		// learned, magic level, level, mana, premium, ...) without casting it.
		// The result is "ok" or the cancel message the player would see.
		bool cast(const std::string& name, std::string& error) {
			InstantSpell* spell = g_spells->getInstantSpellByName(name);
			if (!spell) {
				spell = g_spells->getInstantSpell(name);
			}
			if (!spell) {
				error = "no instant spell named \"" + name + "\"";
				return false;
			}

			lastCancel = RETURNVALUE_NOERROR;
			player->earliestSpellTime = 0;
			const bool allowed = spell->playerSpellCheck(player);
			if (allowed) {
				castResult = "ok";
			} else if (lastCancel != RETURNVALUE_NOERROR) {
				castResult = getReturnMessage(lastCancel);
			} else {
				castResult = "refused without a message";
			}
			return true;
		}

		bool expectCast(const std::string& text, std::string& error) {
			if (castResult.empty()) {
				error = "expectcast without a cast before it";
				return false;
			}
			const std::string result = castResult;
			castResult.clear();
			const bool matches = text == "ok" ? result == "ok" : result.find(text) != std::string::npos;
			if (!matches) {
				error = "expected cast result \"" + text + "\", got \"" + result + "\"";
				return false;
			}
			return true;
		}

		// Runs Lua code in the server's Lua state, with the test player in the
		// global "player". The code must return true; anything else fails the
		// test, and a second return value is printed as the reason.
		bool runLua(const std::string& code, const std::string& chunkName, std::string& error) {
			lua_State* L = g_luaEnvironment.getLuaState();
			if (!L) {
				error = "no Lua state";
				return false;
			}

			const int top = lua_gettop(L);
			LuaScriptInterface::pushUserdata<Player>(L, player);
			LuaScriptInterface::setMetatable(L, -1, "Player");
			lua_setglobal(L, "player");

			if (!LuaScriptInterface::reserveScriptEnv()) {
				error = "no free Lua script environment";
				return false;
			}

			bool passed = false;
			if (luaL_loadbuffer(L, code.data(), code.size(), chunkName.c_str()) != 0) {
				error = "Lua syntax error: " + LuaScriptInterface::popString(L);
			} else if (lua_pcall(L, 0, 2, 0) != 0) {
				error = "Lua error: " + LuaScriptInterface::popString(L);
			} else {
				passed = lua_isboolean(L, -2) && lua_toboolean(L, -2);
				if (!passed) {
					const char* reason = lua_tostring(L, -1);
					error = "Lua check failed: " + std::string(reason ? reason : "the code did not return true");
				}
			}

			LuaScriptInterface::resetScriptEnv();
			lua_settop(L, top);
			lua_pushnil(L);
			lua_setglobal(L, "player");
			return passed;
		}

		static Tile* playerTile() {
			Tile* tile = g_game.map.getTile(PLAYER_POSITION);
			if (!tile) {
				tile = new StaticTile(PLAYER_POSITION.x, PLAYER_POSITION.y, PLAYER_POSITION.z);
				g_game.map.setTile(PLAYER_POSITION, tile);
			}
			return tile;
		}

		static Player* createPlayer(const std::string& name) {
			Player* newPlayer = new Player(nullptr);
			newPlayer->incrementReferenceCounter();
			newPlayer->setID();
			newPlayer->setName(name);
			newPlayer->setGroup(g_game.groups.getGroup(1));
			newPlayer->setVocation(VOCATION_NONE);
			newPlayer->position = PLAYER_POSITION;
			// Enough mana and soul for any spell, so a cast test only meets
			// the checks it sets up itself.
			newPlayer->mana = newPlayer->manaMax = 100000;
			newPlayer->soul = 200;
			// Spell checks read the zone of the player's tile. There is no map,
			// so the player stands on a plain tile of its own.
			newPlayer->currentTile = playerTile();
			return newPlayer;
		}

		// The test player, or a player or monster a test line has made.
		// Returns nullptr and sets the error if there is none with that name.
		Creature* findCreature(const std::string& name, std::string& error) const {
			if (name == player->getName()) {
				return player;
			}
			auto it = others.find(name);
			if (it == others.end()) {
				error = "no player or monster named \"" + name + "\" in this test";
				return nullptr;
			}
			return it->second;
		}

		bool isNameFree(const std::string& name, std::string& error) const {
			if (name.empty() || name == player->getName() || others.find(name) != others.end()) {
				error = "the name \"" + name + "\" is empty or already used in this test";
				return false;
			}
			return true;
		}

		bool createOtherPlayer(const std::vector<std::string>& words, std::string& error) {
			if (words.size() != 1) {
				error = "usage: otherplayer <name>";
				return false;
			}
			if (!isNameFree(words[0], error)) {
				return false;
			}
			others[words[0]] = createPlayer(words[0]);
			return true;
		}

		// The first player is the leader. Players that do not exist are made.
		// Shared experience is turned on.
		bool createParty(const std::vector<std::string>& words, std::string& error) {
			if (words.size() < 2) {
				error = "usage: party <leader> <member> [<member> ...]";
				return false;
			}

			Party* newParty = nullptr;
			for (const std::string& name : words) {
				if (name != player->getName() && others.find(name) == others.end() && !createOtherPlayer({name}, error)) {
					return false;
				}
				Creature* creature = findCreature(name, error);
				Player* member = creature ? creature->getPlayer() : nullptr;
				if (!member) {
					error = "\"" + name + "\" is not a player";
					return false;
				}
				if (member->getParty()) {
					error = "\"" + name + "\" is already in a party";
					return false;
				}

				if (!newParty) {
					newParty = new Party(member);
					parties.push_back(newParty);
				} else if (!newParty->invitePlayer(*member) || !newParty->joinParty(*member)) {
					error = "\"" + name + "\" could not join the party";
					return false;
				}
			}
			newParty->setSharedExperience(newParty->getLeader(), true);
			return true;
		}

		bool createMonster(const std::vector<std::string>& words, std::string& error) {
			static const std::string masterKey = "master=";
			const bool hasMaster = words.size() == 3 && words[2].compare(0, masterKey.size(), masterKey) == 0;
			if (words.size() != 2 && !hasMaster) {
				error = "usage: monster <name> <type> [master=<name>]";
				return false;
			}
			if (!isNameFree(words[0], error)) {
				return false;
			}

			Creature* master = nullptr;
			if (hasMaster) {
				master = findCreature(words[2].substr(masterKey.size()), error);
				if (!master) {
					return false;
				}
			}

			Monster* monster = Monster::createMonster(words[1]);
			if (!monster) {
				error = "unknown monster type \"" + words[1] + "\"";
				return false;
			}
			monster->incrementReferenceCounter();
			monster->setID();
			if (master) {
				monster->setMaster(master);
			}
			others[words[0]] = monster;
			return true;
		}

		// Takes health from the target, with the attacker as the source. This
		// is the step after armor, shielding and immunities.
		bool damage(const std::vector<std::string>& words, std::string& error) {
			int32_t points;
			if (words.size() != 3 || !parseNumber(words[2], points)) {
				error = "usage: damage <attacker> <target> <points>";
				return false;
			}
			Creature* attacker = findCreature(words[0], error);
			Creature* target = attacker ? findCreature(words[1], error) : nullptr;
			if (!target) {
				return false;
			}
			// A death needs a map (corpse, removal), so a test may not cause one.
			if (points >= target->getHealth()) {
				error = "\"" + words[1] + "\" has " + std::to_string(target->getHealth()) + " health and would die";
				return false;
			}
			target->drainHealth(attacker, points);
			return true;
		}

		static bool wait(const std::vector<std::string>& words, std::string& error) {
			int32_t milliseconds;
			if (words.size() != 1 || !parseNumber(words[0], milliseconds) || milliseconds > 5000) {
				error = "usage: wait <milliseconds, at most 5000>";
				return false;
			}
			std::this_thread::sleep_for(std::chrono::milliseconds(milliseconds));
			return true;
		}

		// Reads "<player> <yes|no>" and finds the player's party.
		Party* readPartyCheck(const std::string& command, const std::vector<std::string>& words, bool& expected, std::string& error) const {
			if (words.size() != 2 || (words[1] != "yes" && words[1] != "no")) {
				error = "usage: " + command + " <player> <yes|no>";
				return nullptr;
			}
			expected = words[1] == "yes";

			Creature* creature = findCreature(words[0], error);
			if (!creature) {
				return nullptr;
			}
			const Player* member = creature->getPlayer();
			Party* memberParty = member ? member->getParty() : nullptr;
			if (!memberParty) {
				error = "\"" + words[0] + "\" is not in a party";
			}
			return memberParty;
		}

		bool expectActive(const std::vector<std::string>& words, std::string& error) const {
			bool expected;
			const Party* memberParty = readPartyCheck("expectactive", words, expected, error);
			if (!memberParty) {
				return false;
			}
			if (memberParty->isMemberActive(findCreature(words[0], error)->getPlayer()) != expected) {
				error = "expected " + words[0] + " to be " + (expected ? "active" : "inactive") + " in the party";
				return false;
			}
			return true;
		}

		bool expectShared(const std::vector<std::string>& words, std::string& error) const {
			bool expected;
			Party* memberParty = readPartyCheck("expectshared", words, expected, error);
			if (!memberParty) {
				return false;
			}
			// The server also refreshes this right before it pays out a kill.
			memberParty->updateSharedExperience();
			if (memberParty->isSharedExperienceEnabled() != expected) {
				error = "expected shared experience to be " + std::string(expected ? "on" : "off") + " in the party of " + words[0];
				return false;
			}
			return true;
		}

		// The corpse of the test's own monster.
		bool setCorpse(const std::vector<std::string>& words, std::string& error) {
			int32_t itemId;
			if (words.size() != 1 || !parseNumber(words[0], itemId) || !Item::items[itemId].isContainer()) {
				error = "usage: corpse <id of a container item>";
				return false;
			}
			lootMonster->info.lookcorpse = static_cast<uint16_t>(itemId);
			return true;
		}

		// Adds loot to the test's own monster.
		bool addLoot(const std::vector<std::string>& words, std::string& error) {
			int32_t itemId, countMax, chance;
			const bool isRaidLoot = words.size() == 4 && words[3] == "raid";
			if ((words.size() != 3 && !isRaidLoot) || !parseNumber(words[0], itemId) || !parseNumber(words[1], countMax) || !parseNumber(words[2], chance)) {
				error = "usage: loot <item id> <max count> <chance> [raid]";
				return false;
			}
			if (Item::items[itemId].id == 0) {
				error = "unknown item " + words[0];
				return false;
			}
			LootBlock lootBlock;
			lootBlock.id = static_cast<uint16_t>(itemId);
			lootBlock.countmax = countMax;
			lootBlock.chance = chance;
			(isRaidLoot ? raidLoot : lootMonster->info.lootItems).push_back(lootBlock);
			return true;
		}

		// Makes monsters and drops their loot into corpses. The result goes in
		// the Lua global "drops": for each item id the average amount per kill,
		// the share of kills that had the item, and the largest stack.
		bool kill(const std::vector<std::string>& words, std::string& error) {
			int32_t kills;
			if (words.empty() || words.size() > 2 || !parseNumber(words[0], kills) || kills == 0) {
				error = "usage: kill <times> [monster type]";
				return false;
			}

			struct Drop {
				uint64_t amount = 0;
				uint32_t kills = 0;
				uint32_t maxStack = 0;
			};
			std::map<uint16_t, Drop> drops;
			for (int32_t i = 0; i < kills; ++i) {
				Monster* monster = words.size() == 2 ? Monster::createMonster(words[1]) : new Monster(lootMonster.get(), &raidLoot);
				if (!monster) {
					error = "unknown monster type \"" + words[1] + "\"";
					return false;
				}
				monster->incrementReferenceCounter();
				monster->setID();

				Item* corpseItem = Item::CreateItem(monster->getLookCorpse());
				Container* corpse = corpseItem ? corpseItem->getContainer() : nullptr;
				if (!corpse) {
					error = "the monster has no corpse that holds items";
					if (corpseItem) {
						corpseItem->decrementReferenceCounter();
					}
					monster->decrementReferenceCounter();
					return false;
				}
				monster->dropLoot(corpse, nullptr);

				std::set<uint16_t> seen;
				for (ContainerIterator it = corpse->iterator(); it.hasNext(); it.advance()) {
					const Item* item = *it;
					Drop& drop = drops[item->getID()];
					drop.amount += item->getItemCount();
					drop.maxStack = std::max<uint32_t>(drop.maxStack, item->getItemCount());
					if (seen.insert(item->getID()).second) {
						++drop.kills;
					}
				}
				corpse->decrementReferenceCounter();
				monster->decrementReferenceCounter();
			}

			lua_State* L = g_luaEnvironment.getLuaState();
			lua_createtable(L, 0, drops.size());
			for (const auto& [itemId, drop] : drops) {
				lua_createtable(L, 0, 3);
				LuaScriptInterface::setField(L, "amount", static_cast<double>(drop.amount) / kills);
				LuaScriptInterface::setField(L, "share", static_cast<double>(drop.kills) / kills);
				LuaScriptInterface::setField(L, "maxStack", drop.maxStack);
				lua_rawseti(L, -2, itemId);
			}
			lua_setglobal(L, "drops");
			return true;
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
					} else if (key == "promoted") {
						// NPC scripts read promotion from storage 30018.
						if (booleanString(value)) {
							player->storageMap[30018] = 1;
						} else {
							player->storageMap.erase(30018);
						}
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

		// Releases the parties, monsters and other players of a test. Must run
		// before releasePlayer: the test player can be a party member or a master.
		void releaseOthers() {
			for (Party* party : parties) {
				party->disband(); // deletes the party
			}
			parties.clear();

			// A summon and its master hold references to each other.
			for (const auto& [name, creature] : others) {
				creature->setMaster(nullptr);
			}
			for (const auto& [name, creature] : others) {
				if (Player* otherPlayer = creature->getPlayer()) {
					otherPlayer->currentTile = nullptr;
				}
				// A monster that took damage is in the server's list of creatures
				// to check, which holds a reference. The checks never run here.
				for (auto& checkList : g_game.checkCreatureLists) {
					if (checkList.remove(creature) != 0) {
						creature->decrementReferenceCounter();
					}
				}
				creature->decrementReferenceCounter();
			}
			others.clear();
		}

		void releasePlayer() {
			if (player) {
				player->currentTile = nullptr;
				player->decrementReferenceCounter();
				player = nullptr;
			}
		}

		Npc* npc = nullptr;
		Player* player = nullptr;
		std::map<std::string, Creature*> others; // extra players and monsters, by name in the test
		std::vector<Party*> parties;
		std::unique_ptr<MonsterType> lootMonster; // the test's own monster, for "loot" and "kill"
		std::vector<LootBlock> raidLoot;
		std::deque<std::string> replies;
		std::string castResult;
		ReturnValue lastCancel = RETURNVALUE_NOERROR;
		std::map<ConfigManager::boolean_config_t, bool> loadedConfig;
		std::map<ConfigManager::integer_config_t, int32_t> loadedNumberConfig;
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
