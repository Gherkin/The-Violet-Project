-- Checks for the averages that a "kill" line puts in the global "drops".

local function near(what, value, expected, tolerance)
	if math.abs(value - expected) <= expected * tolerance then
		return true
	end
	return false, ("%s: expected about %.4f, got %.4f"):format(what, expected, value)
end

-- The average amount of the item per kill. The tolerance (default 3%) is wide
-- enough for the random spread over 50000 kills.
function amountIs(itemId, expected, tolerance)
	return near("amount of item " .. itemId, drops[itemId] and drops[itemId].amount or 0, expected, tolerance or 0.03)
end

-- The part of the kills that had the item, from 0 to 1.
function shareIs(itemId, expected, tolerance)
	return near("share of kills with item " .. itemId, drops[itemId] and drops[itemId].share or 0, expected, tolerance or 0.03)
end

return true
