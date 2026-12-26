// Copyright 2023 The Forgotten Server Authors and Alejandro Mujica for many specific source code changes, All rights reserved.
// Use of this source code is governed by the GPL-2.0 License that can be found in the LICENSE file.

#pragma once

#include <cstdio>
#include <ctime>
#include <optional>
#include <string>

// A date and time that comes back every year, in the server's local time.
// Used by the "yearly" attribute in data/raids/raids.xml.
class YearlyDate
{
	public:
		// Reads "MM-DD HH:MM". Returns nothing if the text is not a valid date.
		// 02-29 is not valid, because most years do not have it.
		static std::optional<YearlyDate> parse(const std::string& text) {
			static constexpr int daysInMonth[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};

			YearlyDate date;
			char rest;
			if (std::sscanf(text.c_str(), "%2d-%2d %2d:%2d%c", &date.month, &date.day, &date.hour, &date.minute, &rest) != 4) {
				return std::nullopt;
			}

			if (date.month < 1 || date.month > 12 || date.day < 1 || date.day > daysInMonth[date.month - 1] ||
			    date.hour < 0 || date.hour > 23 || date.minute < 0 || date.minute > 59) {
				return std::nullopt;
			}
			return date;
		}

		// This year's date, or next year's if the day is already over.
		// On the day itself the result can be earlier than now.
		time_t current(time_t now) const {
			const tm local = *std::localtime(&now);
			const int today = (local.tm_mon + 1) * 100 + local.tm_mday;
			return inYear(local.tm_year + (today > month * 100 + day ? 1 : 0));
		}

		// The date in the year after "time". After a run, save the one that
		// follows the planned date.
		time_t nextYear(time_t time) const {
			return inYear(std::localtime(&time)->tm_year + 1);
		}

		// The date to use when "saved" was stored earlier. Next year's date
		// means that this year's run is done, so it is kept. Anything else is
		// replaced by the current date.
		time_t fromSaved(time_t saved, time_t now) const {
			return saved == nextYear(now) ? saved : current(now);
		}

	private:
		YearlyDate() = default;

		// year is counted from 1900, as in tm.
		time_t inYear(int year) const {
			tm local = {};
			local.tm_year = year;
			local.tm_mon = month - 1;
			local.tm_mday = day;
			local.tm_hour = hour;
			local.tm_min = minute;
			local.tm_isdst = -1;
			return std::mktime(&local);
		}

		int month = 0;
		int day = 0;
		int hour = 0;
		int minute = 0;
};
