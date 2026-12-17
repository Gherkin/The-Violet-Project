// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#pragma once

#include <cstddef>
#include <cstdint>
#include <sstream>
#include <string>
#include <string_view>

// Levels. The names carry a prefix because ERROR and DEBUG are macros on some platforms.
enum class LogLevel : uint8_t {
	LEVEL_ERROR,
	LEVEL_WARNING,
	LEVEL_INFO,
	LEVEL_DEBUG,
	LEVEL_TRACE,
};

// Categories. Add a new one here and in the name table in logger.cpp.
enum class LogCategory : uint8_t {
	NET,      // connections, sockets, timeouts, encryption
	PROTOCOL, // game packets: opcodes in and out, dropped packets
	LOGIN,    // failed logins, IP and account locks

	COUNT
};

namespace logger {

// Sets the enabled levels from the loggerFlags string in config.lua.
// Each comma-separated token is either a level ("debug"), which turns that level
// on for every category, or "level:category" ("debug:net"), which turns it on
// for one category. "trace" also turns on "debug".
void configure(const std::string& flags);

bool isEnabled(LogLevel level, LogCategory category);

// Writes one line: "<time> [<level>] [<category>] <message>".
void write(LogLevel level, LogCategory category, std::string_view message);

// Formats bytes as space-separated hex, for example "0a ff 12".
std::string hexDump(const uint8_t* data, size_t length);

}

// The message is a stream expression and is only built when the level is enabled:
//   LOG_DEBUG(LogCategory::NET, "closing " << convertIPToString(ip));
#define TVP_LOG(level, category, stream) \
	do { \
		if (logger::isEnabled((level), (category))) { \
			std::ostringstream tvpLogStream; \
			tvpLogStream << stream; \
			logger::write((level), (category), tvpLogStream.str()); \
		} \
	} while (false)

#define LOG_ERROR(category, stream) TVP_LOG(LogLevel::LEVEL_ERROR, category, stream)
#define LOG_WARNING(category, stream) TVP_LOG(LogLevel::LEVEL_WARNING, category, stream)
#define LOG_INFO(category, stream) TVP_LOG(LogLevel::LEVEL_INFO, category, stream)
#define LOG_DEBUG(category, stream) TVP_LOG(LogLevel::LEVEL_DEBUG, category, stream)
#define LOG_TRACE(category, stream) TVP_LOG(LogLevel::LEVEL_TRACE, category, stream)
