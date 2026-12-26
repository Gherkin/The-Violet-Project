// Tests of YearlyDate (src/yearlydate.h). Run by tests/run-tests.sh.

#include "yearlydate.h"

#include <cstdlib>
#include <iostream>

static int failures = 0;

static void check(bool ok, const std::string& what)
{
	if (!ok) {
		std::cout << "FAILED: " << what << std::endl;
		++failures;
	}
}

static time_t at(int year, int month, int day, int hour, int minute)
{
	tm local = {};
	local.tm_year = year - 1900;
	local.tm_mon = month - 1;
	local.tm_mday = day;
	local.tm_hour = hour;
	local.tm_min = minute;
	local.tm_isdst = -1;
	return mktime(&local);
}

static void testDates(const char* zone)
{
	setenv("TZ", zone, 1);
	tzset();
	const std::string in = std::string(" in ") + zone;

	const YearlyDate date = *YearlyDate::parse("10-31 14:00");
	const time_t old = 1130763600; // the 2005 date raids.xml used to have
	const time_t run2026 = at(2026, 10, 31, 14, 0);
	const time_t run2027 = at(2027, 10, 31, 14, 0);

	check(date.fromSaved(old, at(2026, 12, 26, 12, 0)) == run2027, "old date, after the day: next year" + in);
	check(date.fromSaved(old, at(2026, 3, 1, 12, 0)) == run2026, "old date, before the day: this year" + in);
	check(date.fromSaved(run2026, at(2026, 10, 31, 4, 35)) == run2026, "restart before the run keeps the date" + in);
	check(date.fromSaved(run2026, at(2026, 10, 31, 18, 0)) == run2026, "late start on the day still runs" + in);
	check(date.nextYear(at(2026, 10, 31, 14, 0)) == run2027, "after the run: next year" + in);
	check(date.fromSaved(run2027, at(2026, 10, 31, 18, 0)) == run2027, "restart after the run does not repeat it" + in);
	check(date.fromSaved(run2027, at(2027, 1, 1, 0, 0)) == run2027, "new year keeps the date" + in);
	check(date.fromSaved(run2026, at(2026, 11, 1, 0, 0)) == run2027, "a missed day is skipped" + in);

	const YearlyDate newYear = *YearlyDate::parse("01-01 00:00");
	check(newYear.current(at(2026, 12, 31, 23, 59)) == at(2027, 1, 1, 0, 0), "1 January, seen from 31 December" + in);
	check(newYear.current(at(2027, 1, 1, 0, 0)) == at(2027, 1, 1, 0, 0), "1 January, at the exact time" + in);

	// Due on 31 December, but started after midnight because another raid was running
	const YearlyDate yearEnd = *YearlyDate::parse("12-31 23:50");
	const time_t end2027 = at(2027, 12, 31, 23, 50);
	check(yearEnd.nextYear(at(2026, 12, 31, 23, 50)) == end2027, "31 December, after the run: next year" + in);
	check(yearEnd.fromSaved(end2027, at(2027, 1, 1, 0, 15)) == end2027, "31 December, restart after a late run keeps the date" + in);
}

int main()
{
	for (const char* text : {"10-31 14:00", "01-01 00:00", "12-31 23:59", "02-28 09:05"}) {
		check(YearlyDate::parse(text).has_value(), std::string("valid: ") + text);
	}
	for (const char* text : {"", "10-31", "31-10 14:00", "00-10 14:00", "02-29 14:00", "04-31 14:00",
	                         "10-31 24:00", "10-31 14:60", "10-31 14:00x", "1130763600"}) {
		check(!YearlyDate::parse(text), std::string("not valid: \"") + text + "\"");
	}

	testDates("UTC0");
	testDates("CET-1CEST,M3.5.0,M10.5.0/3");

	if (failures != 0) {
		return EXIT_FAILURE;
	}
	std::cout << ">> yearly raid dates: all passed" << std::endl;
	return EXIT_SUCCESS;
}
