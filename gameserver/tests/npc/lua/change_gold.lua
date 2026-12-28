-- Defines useCoin(itemId): the test player uses the first such coin they carry.
-- Returns what the action's onUse returned; false means the player is told
-- "You cannot use this object."
--
-- The action script registers its onUse with Action(), so it is loaded here
-- with a stand-in Action that keeps the table.

function useCoin(itemId)
	local action = {}
	function action:id() end
	function action:register() end

	local realAction = Action
	Action = function() return action end
	local loaded, loadError = pcall(dofile, "data/scripts/actions/other/change_gold.lua")
	Action = realAction
	if not loaded then
		error("cannot load change_gold.lua: " .. tostring(loadError))
	end

	for slot = CONST_SLOT_HEAD, CONST_SLOT_AMMO do
		local item = player:getSlotItem(slot)
		if item and item:getId() == itemId then
			local position = player:getPosition()
			return action.onUse(player, item, position, nil, position)
		end
	end
	error("the player has no item " .. itemId)
end

-- The player's coins as "gold/platinum/crystal".
function coins()
	return player:getItemCount(ITEM_GOLD_COIN) .. "/" .. player:getItemCount(ITEM_PLATINUM_COIN) .. "/" .. player:getItemCount(ITEM_CRYSTAL_COIN)
end

return true
