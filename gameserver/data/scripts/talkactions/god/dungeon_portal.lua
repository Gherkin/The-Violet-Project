-- /dungeon: put a dungeon entry portal one tile in front of the god.
-- For testing data/scripts/lib/dungeon.lua.

local talkaction = TalkAction("/dungeon")

function talkaction.onSay(player, words, param)
	if not player:getGroup():getAccess() then
		return true
	end

	if player:getAccountType() < ACCOUNT_TYPE_GOD then
		return false
	end

	local position = player:getPosition()
	position:getNextPosition(player:getDirection())

	local portal = Game.createItem(Dungeon.portalId, 1, position)
	if portal then
		portal:setActionId(DUNGEON_ENTRY_AID)
		position:sendMagicEffect(CONST_ME_MAGIC_RED)
	else
		player:sendCancelMessage("Could not place the portal here.")
		player:getPosition():sendMagicEffect(CONST_ME_POFF)
	end
	return false
end

talkaction:register()
