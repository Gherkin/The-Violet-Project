function Container.isContainer(self)
	return true
end

-- How many of a loot item drop. Same rules as Monster::addLoot in monster.cpp.
local function getLootAmount(item, itemType)
	if itemType:isStackable() then
		local maxCount = math.max(1, item.maxCount)
		local chance = math.min(item.chance, MAX_LOOTCHANCE) * configManager.getNumber(configKeys.RATE_LOOT)
		if chance > MAX_LOOTCHANCE then
			-- A chance cannot go above 100%, so the rest becomes more rolls of the
			-- amount: 250% is two rolls and a 50% chance of a third.
			local rolls = math.floor(chance / MAX_LOOTCHANCE)
			if math.random(1, MAX_LOOTCHANCE) <= chance % MAX_LOOTCHANCE then
				rolls = rolls + 1
			end

			local amount = 0
			for i = 1, rolls do
				amount = amount + math.random(1, maxCount)
			end
			return amount
		end

		if getLootRandom() < item.chance then
			return math.random(1, maxCount)
		end
		return 0
	end

	if getLootRandom() < item.chance then
		return 1
	end
	return 0
end

-- Adds one item or one stack of a loot item. Returns false if it cannot be made.
local function addLootStack(container, item, itemType, count)
	local subType = count
	if itemType:isFluidContainer() then
		subType = math.max(0, item.subType)
	end

	local tmpItem = Game.createItem(item.itemId, subType)
	if not tmpItem then
		return false
	end

	if tmpItem:isContainer() then
		local extraStacks = {}
		for i = 1, #item.childLoot do
			if not tmpItem:createLootItem(item.childLoot[i], extraStacks) then
				tmpItem:remove()
				return false
			end
		end
		tmpItem:addExtraLootStacks(extraStacks)

		if #item.childLoot > 0 and tmpItem:getSize() == 0 then
			tmpItem:remove()
			return true
		end
	end

	if item.subType ~= -1 then
		tmpItem:setAttribute(ITEM_ATTRIBUTE_CHARGES, item.subType)
	end

	if item.actionId ~= -1 then
		tmpItem:setActionId(item.actionId)
	end

	if item.text and item.text ~= "" then
		tmpItem:setText(item.text)
	end

	local ret = container:addItemEx(tmpItem)
	if ret ~= RETURNVALUE_NOERROR then
		tmpItem:remove()
	end
	return true
end

-- Rolls a loot item and adds it, if it drops. Stacks after the first go in the
-- table extraStacks. Give that to addExtraLootStacks after all other loot, so
-- the extra stacks do not take the slots of other loot.
function Container.createLootItem(self, item, extraStacks)
	if self:getEmptySlots() == 0 then
		return true
	end

	local itemType = ItemType(item.itemId)
	local amount = getLootAmount(item, itemType)
	if amount == 0 then
		return true
	end

	local count = math.min(100, amount)
	if not addLootStack(self, item, itemType, count) then
		return false
	end

	amount = amount - count
	while amount > 0 do
		count = math.min(100, amount)
		table.insert(extraStacks, {item = item, itemType = itemType, count = count})
		amount = amount - count
	end
	return true
end

-- Adds stacks from createLootItem while there are empty slots, and takes them
-- out of the table.
function Container.addExtraLootStacks(self, extraStacks)
	while #extraStacks > 0 and self:getEmptySlots() > 0 do
		local stack = table.remove(extraStacks, 1)
		addLootStack(self, stack.item, stack.itemType, stack.count)
	end
end
