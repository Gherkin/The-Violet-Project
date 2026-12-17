// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#include "otpch.h"

#include "ban.h"
#include "configmanager.h"
#include "database.h"
#include "databasetasks.h"
#include "logger.h"
#include "tools.h"

#include <fmt/format.h>

extern ConfigManager g_config;

namespace {

uint64_t configDuration(ConfigManager::integer_config_t what)
{
	return std::max<int32_t>(0, g_config.getNumber(what));
}

}

bool Ban::acceptConnection(uint32_t clientIP)
{
	std::lock_guard<std::recursive_mutex> lockClass(lock);

	uint64_t currentTime = OTSYS_TIME();

	auto handshake = handshakeMap.find(clientIP);
	if (handshake != handshakeMap.end() && currentTime < handshake->second.blockedUntil) {
		return false;
	}

	auto it = ipConnectMap.find(clientIP);
	if (it == ipConnectMap.end()) {
		ipConnectMap.emplace(clientIP, ConnectBlock(currentTime, 0, 1));
		return true;
	}

	ConnectBlock& connectBlock = it->second;
	if (connectBlock.blockTime > currentTime) {
		connectBlock.blockTime += 250;
		return false;
	}

	int64_t timeDiff = currentTime - connectBlock.lastAttempt;
	connectBlock.lastAttempt = currentTime;
	if (timeDiff <= 5000) {
		if (++connectBlock.count > 5) {
			connectBlock.count = 0;
			if (timeDiff <= 500) {
				connectBlock.blockTime = currentTime + 3000;
				return false;
			}
		}
	} else {
		connectBlock.count = 1;
	}
	return true;
}

void Ban::registerFailedHandshake(uint32_t clientIP)
{
	const int32_t maxFailures = g_config.getNumber(ConfigManager::FAILED_HANDSHAKES_IP_BLOCK);
	if (clientIP == 0 || maxFailures <= 0) {
		return;
	}

	std::lock_guard<std::recursive_mutex> lockClass(lock);

	const uint64_t now = OTSYS_TIME();
	pruneHandshakeMap(now);

	HandshakeBlock& state = handshakeMap[clientIP];

	// Forget earlier blocks once the IP has been quiet for long enough: no
	// failed handshake and no running block for ipLockHistoryDuration.
	const uint64_t lastActivity = std::max(state.lastFailure, state.blockedUntil);
	if (state.blockCount > 0 && now > lastActivity + configDuration(ConfigManager::IP_LOCK_HISTORY_DURATION)) {
		state.blockCount = 0;
	}

	if (state.failures == 0 || now > state.windowStart + configDuration(ConfigManager::HANDSHAKE_FAILURE_WINDOW)) {
		state.windowStart = now;
		state.failures = 0;
	}

	state.lastFailure = now;
	if (++state.failures < static_cast<uint32_t>(maxFailures)) {
		return;
	}

	// Each block in a row lasts twice as long as the one before, up to the cap.
	const uint64_t base = configDuration(ConfigManager::HANDSHAKE_BLOCK_DURATION);
	const uint64_t cap = std::max(base, configDuration(ConfigManager::IP_LOCK_MAX_DURATION));
	uint64_t duration = base;
	for (uint32_t i = 0; i < state.blockCount && duration < cap; ++i) {
		duration *= 2;
	}
	duration = std::min(duration, cap);

	state.blockCount++;
	state.failures = 0;
	state.blockedUntil = now + duration;
	LOG_WARNING(LogCategory::LOGIN, "IP " << convertIPToString(clientIP) << " blocked for " << duration / 1000
		<< " s (block " << state.blockCount << " in a row) after " << maxFailures
		<< " connections that closed before a valid login or status query");
}

void Ban::pruneHandshakeMap(uint64_t now)
{
	// Sweep at most once a minute, so a scan from many IPs cannot grow the map
	// for ever.
	if (now < lastHandshakePrune + 60 * 1000) {
		return;
	}
	lastHandshakePrune = now;

	const uint64_t window = configDuration(ConfigManager::HANDSHAKE_FAILURE_WINDOW);
	const uint64_t history = configDuration(ConfigManager::IP_LOCK_HISTORY_DURATION);
	for (auto it = handshakeMap.begin(); it != handshakeMap.end();) {
		const HandshakeBlock& state = it->second;
		const bool windowOver = now > state.windowStart + window;
		const bool blockOver = now >= state.blockedUntil;
		const bool historyOver = state.blockCount == 0 || now > std::max(state.lastFailure, state.blockedUntil) + history;
		if (windowOver && blockOver && historyOver) {
			it = handshakeMap.erase(it);
		} else {
			++it;
		}
	}
}

bool IOBan::isAccountBanned(uint32_t accountId, BanInfo& banInfo)
{
	Database& db = Database::getInstance();

	DBResult_ptr accountBanResult = db.storeQuery(fmt::format("SELECT `reason`, `expires_at`, `banned_at`, `banned_by` FROM `account_bans` WHERE `account_id` = {:d}", accountId));
	if (!accountBanResult) {
		return false;
	}

	DBResult_ptr responsibleResult = db.storeQuery(fmt::format("SELECT `name` FROM `players` WHERE `id` = {:d}", accountBanResult->getNumber<uint32_t>("banned_by")));

	int64_t expiresAt = accountBanResult->getNumber<int64_t>("expires_at");
	if (expiresAt != 0 && time(nullptr) > expiresAt) {
		// Move the ban to history if it has expired
		g_databaseTasks.addTask(fmt::format("INSERT INTO `account_ban_history` (`account_id`, `reason`, `banned_at`, `expired_at`, `banned_by`) VALUES ({:d}, {:s}, {:d}, {:d}, {:d})", accountId, db.escapeString(accountBanResult->getString("reason")), accountBanResult->getNumber<time_t>("banned_at"), expiresAt, accountBanResult->getNumber<uint32_t>("banned_by")));
		g_databaseTasks.addTask(fmt::format("DELETE FROM `account_bans` WHERE `account_id` = {:d}", accountId));
		return false;
	}

	banInfo.expiresAt = expiresAt;
	banInfo.reason = accountBanResult->getString("reason");

	if (responsibleResult) {
		banInfo.bannedBy = responsibleResult->getString("name");
	} else {
		banInfo.bannedBy = "Server";
	}

	return true;
}

bool IOBan::isIpBanned(uint32_t clientIP, BanInfo& banInfo)
{
	if (clientIP == 0) {
		return false;
	}

	Database& db = Database::getInstance();

	DBResult_ptr ipBanResult = db.storeQuery(fmt::format("SELECT `reason`, `expires_at`, `banned_by` FROM `ip_bans` WHERE `ip` = {:d}", clientIP));
	if (!ipBanResult) {
		return false;
	}

	DBResult_ptr responsibleResult = db.storeQuery(fmt::format("SELECT `name` FROM `players` WHERE `id` = {:d}", ipBanResult->getNumber<uint32_t>("banned_by")));

	int64_t expiresAt = ipBanResult->getNumber<int64_t>("expires_at");
	if (expiresAt != 0 && time(nullptr) > expiresAt) {
		g_databaseTasks.addTask(fmt::format("DELETE FROM `ip_bans` WHERE `ip` = {:d}", clientIP));
		return false;
	}

	banInfo.expiresAt = expiresAt;
	banInfo.reason = ipBanResult->getString("reason");
	if (responsibleResult) {
		banInfo.bannedBy = responsibleResult->getString("name");
	} else {
		banInfo.bannedBy = "Server";
	}

	return true;
}

bool IOBan::isPlayerNamelocked(uint32_t playerId)
{
	return Database::getInstance().storeQuery(fmt::format("SELECT 1 FROM `player_namelocks` WHERE `player_id` = {:d}", playerId)).get() != nullptr;
}
