#!/usr/bin/env bash
# Runs all game server tests. Used by the Docker test stage and by CI.
#
#   tests/run-tests.sh [path to tfs]      (default: build/tfs)
#
# 1. Checks the spell scripts against the reference list of old magic levels
#    and that the generated .test files are up to date (tests/tools/spelltests.py).
# 2. Runs the NPC and spell tests with spellRequirementSystem unset, "level",
#    "magiclevel", a mixed-case value and an invalid value. The invalid value
#    must print a warning and behave like "level".
# 3. Compiles and runs the test of yearly raid dates (tests/raids).
# Exits non-zero on the first failure and prints that run's full output.

set -euo pipefail

TFS=$(realpath "${1:-build/tfs}")
cd "$(dirname "$0")/.."

LEVEL_TESTS=(--npc-test=tests/npc/common --npc-test=tests/npc/generated/common
	--npc-test=tests/npc/level --npc-test=tests/npc/generated/level)
MAGICLEVEL_TESTS=(--npc-test=tests/npc/common --npc-test=tests/npc/generated/common
	--npc-test=tests/npc/magiclevel --npc-test=tests/npc/generated/magiclevel)

LOG=$(mktemp)
YEARLY_TEST=$(mktemp -d)
trap 'rm -rf "$LOG" "$YEARLY_TEST"' EXIT

# run <description> <spellRequirementSystem value, or "" for unset> <tfs arguments...>
run() {
	local description=$1 value=$2
	shift 2
	echo ">> $description"
	local status=0
	if [ -z "$value" ]; then
		env -u TVP_SPELL_REQUIREMENT_SYSTEM "$TFS" "$@" >"$LOG" 2>&1 || status=$?
	else
		TVP_SPELL_REQUIREMENT_SYSTEM=$value "$TFS" "$@" >"$LOG" 2>&1 || status=$?
	fi
	if [ "$status" -ne 0 ]; then
		cat "$LOG"
		echo "FAILED: $description (exit code $status)"
		exit 1
	fi
	grep -E "^>> NPC tests:" "$LOG"
}

echo ">> spell reference and generated tests"
python3 tests/tools/spelltests.py check

run "spellRequirementSystem unset (default: level)" "" "${LEVEL_TESTS[@]}"
run "spellRequirementSystem = level" "level" "${LEVEL_TESTS[@]}"
run "spellRequirementSystem = magiclevel" "magiclevel" "${MAGICLEVEL_TESTS[@]}"
run "spellRequirementSystem = MagicLevel (case does not matter)" "MagicLevel" "${MAGICLEVEL_TESTS[@]}"
run "spellRequirementSystem = LEVEL (case does not matter)" "LEVEL" "${LEVEL_TESTS[@]}"

run "spellRequirementSystem = foo (invalid: falls back to level)" "foo" "${LEVEL_TESTS[@]}"
if ! grep -qF '[Warning - ConfigManager::load] Unknown spellRequirementSystem "foo", using "level".' "$LOG"; then
	cat "$LOG"
	echo "FAILED: no warning for the invalid spellRequirementSystem value"
	exit 1
fi
echo ">> the invalid value printed its warning"

# The level tests must fail in magiclevel mode, so the runs above really
# depend on the mode they were given.
echo ">> level tests fail in magiclevel mode (as they should)"
if TVP_SPELL_REQUIREMENT_SYSTEM=magiclevel "$TFS" "${LEVEL_TESTS[@]}" >"$LOG" 2>&1; then
	cat "$LOG"
	echo "FAILED: the level tests also passed in magiclevel mode"
	exit 1
fi
grep -E "^>> NPC tests:" "$LOG"

echo ">> yearly raid dates"
"${CXX:-g++}" -std=c++20 -Wall -Werror -Isrc tests/raids/yearlydate_test.cpp -o "$YEARLY_TEST/yearlydate_test"
"$YEARLY_TEST/yearlydate_test"

echo ">> all tests passed"
