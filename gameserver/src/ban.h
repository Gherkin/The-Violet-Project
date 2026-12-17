// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#pragma once

struct BanInfo {
	std::string bannedBy;
	std::string reason;
	time_t expiresAt;
};

struct ConnectBlock {
	constexpr ConnectBlock(uint64_t lastAttempt, uint64_t blockTime, uint32_t count) :
		lastAttempt(lastAttempt), blockTime(blockTime), count(count) {}

	uint64_t lastAttempt;
	uint64_t blockTime;
	uint32_t count;
};

using IpConnectMap = std::map<uint32_t, ConnectBlock>;

// Connections from one IP that closed before a valid first message.
struct HandshakeBlock {
	uint64_t windowStart = 0;   // start of the current counting window
	uint64_t lastFailure = 0;   // time of the last failed handshake
	uint64_t blockedUntil = 0;  // end of the current or last block
	uint32_t failures = 0;      // failed handshakes in the current window
	uint32_t blockCount = 0;    // blocks since the history was last forgotten
};

class Ban
{
	public:
		bool acceptConnection(uint32_t clientIP);

		// A connection from clientIP closed before it sent a valid first
		// message: a login, a game login or a status query.
		void registerFailedHandshake(uint32_t clientIP);

	private:
		void pruneHandshakeMap(uint64_t now);

		IpConnectMap ipConnectMap;
		std::unordered_map<uint32_t, HandshakeBlock> handshakeMap;
		uint64_t lastHandshakePrune = 0;
		std::recursive_mutex lock;
};

class IOBan
{
	public:
		static bool isAccountBanned(uint32_t accountId, BanInfo& banInfo);
		static bool isIpBanned(uint32_t clientIP, BanInfo& banInfo);
		static bool isPlayerNamelocked(uint32_t playerId);
};
