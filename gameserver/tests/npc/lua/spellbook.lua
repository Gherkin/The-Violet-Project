-- Defines spellbookText(): the text the spellbook action shows the test player.
--
-- The action script registers its onUse with Action(), so it is loaded here
-- with a stand-in Action that keeps the table, and Player.showTextDialog is
-- replaced for one call to catch the text instead of sending it to a client.

function spellbookText()
	local action = {}
	function action:id() end
	function action:register() end

	local realAction = Action
	Action = function() return action end
	local loaded, loadError = pcall(dofile, "data/scripts/actions/other/spellbook.lua")
	Action = realAction
	if not loaded then
		error("cannot load spellbook.lua: " .. tostring(loadError))
	end

	local shown
	local realShow = Player.showTextDialog
	Player.showTextDialog = function(self, itemId, text)
		shown = text
		return true
	end
	local used, useError = pcall(action.onUse, player, {getId = function() return 2175 end})
	Player.showTextDialog = realShow
	if not used then
		error("spellbook onUse failed: " .. tostring(useError))
	end
	return shown or ""
end

return true
