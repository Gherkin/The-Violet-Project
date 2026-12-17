// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#include "otpch.h"

#include "logger.h"

#include <chrono>
#include <ctime>
#include <iomanip>

namespace {

constexpr size_t CATEGORY_COUNT = static_cast<size_t>(LogCategory::COUNT);

constexpr std::array<std::string_view, 5> levelNames = {"error", "warning", "info", "debug", "trace"};
constexpr std::array<std::string_view, CATEGORY_COUNT> categoryNames = {"net", "protocol", "login"};

constexpr uint8_t DEFAULT_MASK = (1 << static_cast<uint8_t>(LogLevel::LEVEL_ERROR)) |
                                 (1 << static_cast<uint8_t>(LogLevel::LEVEL_WARNING)) |
                                 (1 << static_cast<uint8_t>(LogLevel::LEVEL_INFO));

// One bit per level, one mask per category. Read from network threads, written on config load.
// The defaults apply until config.lua is loaded.
static_assert(CATEGORY_COUNT == 3, "give the new category a default mask below");
std::array<std::atomic<uint8_t>, CATEGORY_COUNT> levelMasks = {DEFAULT_MASK, DEFAULT_MASK, DEFAULT_MASK};

std::mutex outputLock;

uint8_t levelBit(LogLevel level)
{
	uint8_t bit = 1 << static_cast<uint8_t>(level);
	if (level == LogLevel::LEVEL_TRACE) {
		bit |= 1 << static_cast<uint8_t>(LogLevel::LEVEL_DEBUG);
	}
	return bit;
}

bool parseLevel(std::string_view name, LogLevel& level)
{
	for (size_t i = 0; i < levelNames.size(); ++i) {
		if (levelNames[i] == name) {
			level = static_cast<LogLevel>(i);
			return true;
		}
	}
	return false;
}

bool parseCategory(std::string_view name, size_t& category)
{
	for (size_t i = 0; i < categoryNames.size(); ++i) {
		if (categoryNames[i] == name) {
			category = i;
			return true;
		}
	}
	return false;
}

}

namespace logger {

void configure(const std::string& flags)
{
	std::array<uint8_t, CATEGORY_COUNT> masks{};

	std::vector<std::string> tokens;
	boost::split(tokens, flags, boost::is_any_of(","));
	for (std::string token : tokens) {
		boost::algorithm::trim(token);
		boost::algorithm::to_lower(token);
		if (token.empty() || token == "chat") {
			// "chat" was listed in old config files but has never done anything.
			continue;
		}

		std::string_view levelName = token;
		std::string_view categoryName;
		auto colon = token.find(':');
		if (colon != std::string::npos) {
			levelName = std::string_view(token).substr(0, colon);
			categoryName = std::string_view(token).substr(colon + 1);
		}

		LogLevel level;
		if (!parseLevel(levelName, level)) {
			std::cout << "[Warning - logger::configure] Unknown log level in loggerFlags: \"" << token << "\"" << std::endl;
			continue;
		}

		if (categoryName.empty()) {
			for (auto& mask : masks) {
				mask |= levelBit(level);
			}
			continue;
		}

		size_t category;
		if (!parseCategory(categoryName, category)) {
			std::cout << "[Warning - logger::configure] Unknown log category in loggerFlags: \"" << token << "\"" << std::endl;
			continue;
		}
		masks[category] |= levelBit(level);
	}

	for (size_t i = 0; i < CATEGORY_COUNT; ++i) {
		levelMasks[i].store(masks[i]);
	}
}

bool isEnabled(LogLevel level, LogCategory category)
{
	uint8_t bit = 1 << static_cast<uint8_t>(level);
	return (levelMasks[static_cast<size_t>(category)].load(std::memory_order_relaxed) & bit) != 0;
}

void write(LogLevel level, LogCategory category, std::string_view message)
{
	auto now = std::chrono::system_clock::now();
	std::time_t seconds = std::chrono::system_clock::to_time_t(now);
	auto millis = std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count() % 1000;

	std::tm local{};
#ifdef _WIN32
	localtime_s(&local, &seconds);
#else
	localtime_r(&seconds, &local);
#endif

	std::lock_guard<std::mutex> lock(outputLock);
	std::cout << std::put_time(&local, "%Y-%m-%d %H:%M:%S") << '.' << std::setw(3) << std::setfill('0') << millis << std::setfill(' ')
	          << " [" << levelNames[static_cast<size_t>(level)] << "] [" << categoryNames[static_cast<size_t>(category)] << "] "
	          << message << std::endl;
}

std::string hexDump(const uint8_t* data, size_t length)
{
	static constexpr char digits[] = "0123456789abcdef";

	std::string out;
	out.reserve(length * 3);
	for (size_t i = 0; i < length; ++i) {
		if (i != 0) {
			out.push_back(' ');
		}
		out.push_back(digits[data[i] >> 4]);
		out.push_back(digits[data[i] & 0x0F]);
	}
	return out;
}

}
