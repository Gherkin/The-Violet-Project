-- Procedurally generated dungeons (proof of concept).
--
-- A player steps on an entry portal (action id DUNGEON_ENTRY_AID). The server
-- picks a free slot far outside the real map, generates a room-and-corridor
-- layout, creates the floor tiles, spawns monsters, puts an exit portal
-- (DUNGEON_EXIT_AID) in the last room and teleports the player in.
--
-- Only floor is created. Cells without floor have no ground, so they show as
-- black and cannot be walked on. This avoids wall sprite orientation.
--
-- Cleanup empties the tiles but keeps the Tile objects, so the next dungeon in
-- the same slot reuses them and memory does not grow. Do not use tile:remove()
-- here: Map::removeTile removes items while it iterates the same vector.

DUNGEON_ENTRY_AID = 6901
DUNGEON_EXIT_AID = 6902

Dungeon = {
	slotCount = 4,
	slotOrigin = {x = 40000, y = 40000, z = 7},
	slotSpacing = 200, -- far more than the client view range
	width = 60,
	height = 60,
	groundId = 351, -- dirt floor
	portalId = 1387, -- magic forcefield (teleport type, no destination)
	timeoutMs = 30 * 60 * 1000,
	monsters = {"Rat", "Orc", "Skeleton"},
	slots = {},
}

-- Park-Miller PRNG. Kept in pure Lua so the generator gives the same layout for
-- the same seed and can be tested outside the server. All products stay below
-- 2^53, so plain Lua numbers are exact.
local function newRng(seed)
	local state = seed % 2147483647
	if state <= 0 then
		state = state + 2147483646
	end
	return function(lo, hi)
		state = (state * 16807) % 2147483647
		return lo + (state % (hi - lo + 1))
	end
end

local function cellKey(x, y)
	return x .. "," .. y
end

-- Returns {floor = {list of {x, y}}, rooms = {...}, start = {x, y}, exit = {x, y}}.
-- Coordinates are 0-based offsets inside a width x height area. The outer
-- ring of cells is never used.
function Dungeon.generate(width, height, seed)
	local rand = newRng(seed)
	local rooms = {}
	local maxRooms = 8

	local function overlaps(r)
		for _, o in ipairs(rooms) do
			-- keep one cell between rooms
			if r.x1 - 1 <= o.x2 and r.x2 + 1 >= o.x1 and r.y1 - 1 <= o.y2 and r.y2 + 1 >= o.y1 then
				return true
			end
		end
		return false
	end

	for _ = 1, 60 do
		if #rooms >= maxRooms then
			break
		end
		local w = rand(4, 9)
		local h = rand(4, 9)
		local x1 = rand(1, width - w - 1)
		local y1 = rand(1, height - h - 1)
		local room = {x1 = x1, y1 = y1, x2 = x1 + w - 1, y2 = y1 + h - 1}
		if not overlaps(room) then
			room.cx = math.floor((room.x1 + room.x2) / 2)
			room.cy = math.floor((room.y1 + room.y2) / 2)
			rooms[#rooms + 1] = room
		end
	end

	local set, floor = {}, {}
	local function dig(x, y)
		local key = cellKey(x, y)
		if not set[key] then
			set[key] = true
			floor[#floor + 1] = {x, y}
		end
	end

	for _, r in ipairs(rooms) do
		for x = r.x1, r.x2 do
			for y = r.y1, r.y2 do
				dig(x, y)
			end
		end
	end

	-- L-shaped corridor from each room to the previous one.
	for i = 2, #rooms do
		local a, b = rooms[i - 1], rooms[i]
		local horizontalFirst = rand(0, 1) == 0
		local stepX = a.cx <= b.cx and 1 or -1
		local stepY = a.cy <= b.cy and 1 or -1
		if horizontalFirst then
			for x = a.cx, b.cx, stepX do dig(x, a.cy) end
			for y = a.cy, b.cy, stepY do dig(b.cx, y) end
		else
			for y = a.cy, b.cy, stepY do dig(a.cx, y) end
			for x = a.cx, b.cx, stepX do dig(x, b.cy) end
		end
	end

	local first, last = rooms[1], rooms[#rooms]
	return {
		floor = floor,
		floorSet = set,
		rooms = rooms,
		start = {first.cx, first.cy},
		exit = {last.cx, last.cy},
		rand = rand,
	}
end

function Dungeon.slotPosition(slotIndex, dx, dy)
	local o = Dungeon.slotOrigin
	return Position(o.x + (slotIndex - 1) * Dungeon.slotSpacing + dx, o.y + dy, o.z)
end

function Dungeon.findSlotByPlayer(playerId)
	for i = 1, Dungeon.slotCount do
		local slot = Dungeon.slots[i]
		if slot and slot.playerId == playerId then
			return i
		end
	end
	return nil
end

local function findFreeSlot()
	for i = 1, Dungeon.slotCount do
		if not Dungeon.slots[i] then
			return i
		end
	end
	return nil
end

function Dungeon.build(slotIndex, layout)
	for _, cell in ipairs(layout.floor) do
		local pos = Dungeon.slotPosition(slotIndex, cell[1], cell[2])
		local tile = Game.createTile(pos, true)
		if not tile:getGround() then
			Game.createItem(Dungeon.groundId, 1, pos)
		end
	end

	local exitPos = Dungeon.slotPosition(slotIndex, layout.exit[1], layout.exit[2])
	local portal = Game.createItem(Dungeon.portalId, 1, exitPos)
	if portal then
		portal:setActionId(DUNGEON_EXIT_AID)
	end

	-- Monsters in every room except the first one, where the player arrives.
	local rand = layout.rand
	for i = 2, #layout.rooms do
		local r = layout.rooms[i]
		for _ = 1, rand(1, 3) do
			local name = Dungeon.monsters[rand(1, #Dungeon.monsters)]
			local x, y = rand(r.x1, r.x2), rand(r.y1, r.y2)
			if x ~= layout.exit[1] or y ~= layout.exit[2] then
				Game.createMonster(name, Dungeon.slotPosition(slotIndex, x, y), false, true)
			end
		end
	end
end

function Dungeon.cleanup(slotIndex)
	local slot = Dungeon.slots[slotIndex]
	if not slot then
		return
	end
	Dungeon.slots[slotIndex] = nil

	if slot.timeoutEvent then
		stopEvent(slot.timeoutEvent)
	end

	for _, cell in ipairs(slot.layout.floor) do
		local tile = Tile(Dungeon.slotPosition(slotIndex, cell[1], cell[2]))
		if tile then
			local creatures = tile:getCreatures() or {}
			for _, creature in ipairs(creatures) do
				local player = creature:getPlayer()
				if player then
					player:teleportTo(player:getTown():getTemplePosition())
				else
					creature:remove()
				end
			end

			-- getItems() returns a copy, so removing while iterating is safe.
			local items = tile:getItems() or {}
			for _, item in ipairs(items) do
				item:remove()
			end

			local ground = tile:getGround()
			if ground then
				ground:remove()
			end
		end
	end
end

-- Returns true if the player was moved into a new dungeon.
function Dungeon.enter(player, returnPosition)
	if Dungeon.findSlotByPlayer(player:getId()) then
		player:sendCancelMessage("You are already in a dungeon.")
		return false
	end

	local slotIndex = findFreeSlot()
	if not slotIndex then
		player:sendCancelMessage("All dungeons are in use. Try again later.")
		return false
	end

	local layout = Dungeon.generate(Dungeon.width, Dungeon.height, math.random(1, 2147483646))
	Dungeon.slots[slotIndex] = {
		playerId = player:getId(),
		returnPosition = Position(returnPosition.x, returnPosition.y, returnPosition.z),
		layout = layout,
	}
	Dungeon.build(slotIndex, layout)

	local start = Dungeon.slotPosition(slotIndex, layout.start[1], layout.start[2])
	if not player:teleportTo(start) then
		Dungeon.cleanup(slotIndex)
		player:sendCancelMessage("The dungeon could not be created.")
		return false
	end

	start:sendMagicEffect(CONST_ME_TELEPORT)
	Dungeon.nextToken = (Dungeon.nextToken or 0) + 1
	local slot = Dungeon.slots[slotIndex]
	slot.token = Dungeon.nextToken
	slot.timeoutEvent = addEvent(Dungeon.expire, Dungeon.timeoutMs, slotIndex, slot.token)
	return true
end

-- Timeout handler. The token makes sure a late event never cleans up a newer
-- dungeon that reused the same slot.
function Dungeon.expire(slotIndex, token)
	local slot = Dungeon.slots[slotIndex]
	if slot and slot.token == token then
		slot.timeoutEvent = nil
		Dungeon.cleanup(slotIndex)
	end
end
