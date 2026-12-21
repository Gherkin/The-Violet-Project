// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#pragma once

#include <string>
#include <vector>

// Runs NPC dialogue tests from .test files, without a map, a database or
// a game client. Started with tfs --npc-test=<file or folder>.
// See gameserver/tests/npc/README.md for the file format.
//
// Must run on the dispatcher thread, after items, vocations, spells and
// scripts are loaded. Returns the number of failed tests, or -1 if a test
// file could not be read or has a syntax error.
int runNpcTests(const std::vector<std::string>& paths);
