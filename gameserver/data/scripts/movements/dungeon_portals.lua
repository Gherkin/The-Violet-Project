-- Entry and exit portals for procedurally generated dungeons. See
-- data/scripts/lib/dungeon.lua.

local entry = MoveEvent()

function entry.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end

	if not Dungeon.enter(player, fromPosition) then
		player:teleportTo(fromPosition, true)
	end
	return true
end

entry:aid(DUNGEON_ENTRY_AID)
entry:register()

local exit = MoveEvent()

function exit.onStepIn(creature, item, position, fromPosition)
	local player = creature:getPlayer()
	if not player then
		return true
	end

	local slotIndex = Dungeon.findSlotByPlayer(player:getId())
	local destination
	if slotIndex then
		destination = Dungeon.slots[slotIndex].returnPosition
	else
		destination = player:getTown():getTemplePosition()
	end

	player:teleportTo(destination)
	destination:sendMagicEffect(CONST_ME_TELEPORT)

	-- Clean up after this step-in event has finished, because cleanup removes
	-- the portal item that triggered it.
	if slotIndex then
		addEvent(Dungeon.cleanup, 0, slotIndex)
	end
	return true
end

exit:aid(DUNGEON_EXIT_AID)
exit:register()
