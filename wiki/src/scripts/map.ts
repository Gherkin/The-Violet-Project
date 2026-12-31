// The map page. The address can have x, y and z (the marked tile), zoom (pixels per tile), monster, quest and place (of the quest, from 0).
export {}; // makes this file a module, so that its names are its own

type World = { x: number; y: number; width: number; height: number; towns: { name: string; x: number; y: number }[] };
type Line = [x: number, y: number][];
/** dangerous: the parts of the line near dangerous monsters. */
type Step = { z: number; how?: string; points: Line; dangers?: string; dangerous?: Line[] };
type Goal = { title: string; position: [x: number, y: number, z: number]; steps: Step[] };
type Spawn = [x: number, y: number, z: number, amount: number, seconds: number];

const root = document.querySelector<HTMLElement>('#map')!;
const { base } = root.dataset;
const world: World = JSON.parse(root.dataset.world!);
const canvas = root.querySelector('canvas')!;
const pen = canvas.getContext('2d')!;
const get = <T extends HTMLElement>(name: string) => root.querySelector<T>(`#map-${name}`)!;
const monsterBox = get<HTMLSelectElement>('monster');
const questBox = get<HTMLSelectElement>('quest');
const floorBox = get<HTMLSelectElement>('floor');
const othersBox = get<HTMLInputElement>('others');
const status = get('status');

const GROUND = 7;
const LAST = 15;
const ZOOMS = [0.25, 32] as const;
const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

const address = new URLSearchParams(location.search);
/** A number from the address, or undefined if it is missing or outside the limits. */
function given(name: string, low: number, high: number) {
	const text = address.get(name);
	const value = Number(text);
	return text && value >= low && value <= high ? value : undefined;
}

const thais = world.towns[0]!;
const start = {
	x: given('x', world.x, world.x + world.width - 1),
	y: given('y', world.y, world.y + world.height - 1),
	z: given('z', 0, LAST),
};
let mark = start.x !== undefined && start.y !== undefined ? { x: Math.floor(start.x), y: Math.floor(start.y), z: Math.floor(start.z ?? GROUND) } : undefined;
// The middle of the screen.
const view = { x: (mark ?? thais).x + 0.5, y: (mark ?? thais).y + 0.5, z: mark?.z ?? Math.floor(start.z ?? GROUND), zoom: given('zoom', ...ZOOMS) ?? (mark ? 4 : 2) };
let spawns: Spawn[] = [];
let goals: Goal[] = []; // the places of the quest
let onlyPlace = given('place', 0, 99);
const shownGoals = () => (onlyPlace === undefined ? goals : goals.slice(onlyPlace, onlyPlace + 1));

const pictures = new Map<number, HTMLImageElement>();
function picture(z: number) {
	let image = pictures.get(z);
	if (!image) {
		image = new Image();
		image.onload = redraw;
		image.src = `${base}/img/map/${z}.png`;
		pictures.set(z, image);
	}
	return image;
}

let waiting = false;
function redraw() {
	if (waiting) return;
	waiting = true;
	requestAnimationFrame(() => {
		waiting = false;
		draw();
	});
}

const screenX = (x: number) => (x - view.x) * view.zoom + canvas.clientWidth / 2;
const screenY = (y: number) => (y - view.y) * view.zoom + canvas.clientHeight / 2;

function drawFloor(z: number, strength: number) {
	const image = picture(z);
	if (!image.complete || !image.naturalWidth) return;
	pen.globalAlpha = strength;
	pen.drawImage(image, screenX(world.x), screenY(world.y), world.width * view.zoom, world.height * view.zoom);
	pen.globalAlpha = 1;
}

const STEP = 10; // the radius of a step number
const radius = () => clamp(view.zoom, 3, 8);

/** The number at the end of each step, one for each tile. */
function* stepEnds() {
	const used = new Set<string>();
	for (const { title, position, steps } of shownGoals()) {
		for (const [i, { z, how, points, dangers }] of steps.entries()) {
			const [x, y] = how ? points.at(-1)! : position;
			const key = `${x},${y},${z}`;
			if (used.has(key)) continue;
			used.add(key);
			yield { x, y, z, label: how ? String(i + 1) : '★', text: `${how ? `Step ${i + 1}: ${how}` : title}${dangers ? ` · Danger on this step: up to ${dangers}` : ''}`, next: steps[i + 1] };
		}
		if (!steps.length) yield { x: position[0], y: position[1], z: position[2], label: '★', text: title, next: undefined };
	}
}

function drawRoutes(here: boolean) {
	pen.lineJoin = pen.lineCap = 'round';
	for (const [width, colour, danger] of [[6, '#000', false], [3, '#fd0', false], [9, '#000', true], [6, '#f00', true]] as const) {
		pen.lineWidth = width;
		pen.strokeStyle = colour;
		pen.beginPath();
		for (const { steps } of shownGoals()) {
			for (const { z, points, dangerous = [] } of steps) {
				if ((z === view.z) !== here) continue;
				for (const line of danger ? dangerous : [points]) {
					pen.moveTo(screenX(line[0]![0] + 0.5), screenY(line[0]![1] + 0.5));
					for (const [x, y] of line) pen.lineTo(screenX(x + 0.5), screenY(y + 0.5));
				}
			}
		}
		pen.stroke();
	}
	if (!here) return;
	pen.font = '700 12px sans-serif';
	pen.textAlign = 'center';
	pen.textBaseline = 'middle';
	for (const { x, y, z, label } of stepEnds()) {
		if (z !== view.z) continue;
		const [px, py] = [screenX(x + 0.5), screenY(y + 0.5)];
		pen.beginPath();
		pen.arc(px, py, STEP, 0, 2 * Math.PI);
		pen.fillStyle = '#fd0';
		pen.fill();
		pen.lineWidth = 1.5;
		pen.strokeStyle = '#000';
		pen.stroke();
		pen.fillStyle = '#000';
		pen.fillText(label, px, py + 1);
	}
	pen.textBaseline = 'alphabetic';
}

function draw() {
	const [width, height, sharp] = [canvas.clientWidth, canvas.clientHeight, devicePixelRatio || 1];
	if (canvas.width !== Math.round(width * sharp) || canvas.height !== Math.round(height * sharp)) {
		canvas.width = Math.round(width * sharp);
		canvas.height = Math.round(height * sharp);
	}
	pen.setTransform(sharp, 0, 0, sharp, 0, 0);
	pen.fillStyle = '#000';
	pen.fillRect(0, 0, width, height);
	pen.imageSmoothingEnabled = view.zoom * sharp < 1;
	if (othersBox.checked && view.z !== GROUND) drawFloor(GROUND, 0.25);
	drawFloor(view.z, 1);

	const seen = (x: number, y: number) => x > -20 && y > -20 && x < width + 20 && y < height + 20;
	for (const here of othersBox.checked ? [false, true] : [true]) {
		pen.globalAlpha = here ? 1 : 0.3;
		drawRoutes(here);
		for (const [x, y, z] of spawns) {
			const [px, py] = [screenX(x + 0.5), screenY(y + 0.5)];
			if ((z === view.z) !== here || !seen(px, py)) continue;
			pen.beginPath();
			pen.arc(px, py, radius(), 0, 2 * Math.PI);
			pen.fillStyle = '#e0f';
			pen.fill();
			pen.lineWidth = 1.5;
			pen.strokeStyle = '#fff';
			pen.stroke();
		}
	}
	pen.globalAlpha = 1;

	if (mark && mark.z === view.z) {
		const size = Math.max(view.zoom, 6) / 2 + 5;
		const [px, py] = [screenX(mark.x + 0.5), screenY(mark.y + 0.5)];
		for (const [line, colour] of [[5, '#000'], [2.5, '#fff']] as const) {
			pen.lineWidth = line;
			pen.strokeStyle = colour;
			pen.strokeRect(px - size, py - size, 2 * size, 2 * size);
		}
	}

	pen.font = '600 13px sans-serif';
	pen.textAlign = 'center';
	pen.lineWidth = 3;
	pen.strokeStyle = '#000';
	pen.fillStyle = '#fff';
	for (const { name, x, y } of world.towns) {
		pen.strokeText(name, screenX(x), screenY(y) - 12);
		pen.fillText(name, screenX(x), screenY(y) - 12);
	}
}

function changed() {
	view.x = clamp(view.x, world.x, world.x + world.width);
	view.y = clamp(view.y, world.y, world.y + world.height);
	floorBox.value = String(view.z);
	get<HTMLButtonElement>('up').disabled = view.z === 0;
	get<HTMLButtonElement>('down').disabled = view.z === LAST;
	redraw();
}

function setFloor(z: number) {
	view.z = clamp(z, 0, LAST);
	changed();
}

/** Zooms while the tile under this point of the canvas stays where it is. */
function zoomBy(factor: number, px = canvas.clientWidth / 2, py = canvas.clientHeight / 2) {
	const [dx, dy] = [px - canvas.clientWidth / 2, py - canvas.clientHeight / 2];
	const zoom = clamp(view.zoom * factor, ...ZOOMS);
	view.x += dx / view.zoom - dx / zoom;
	view.y += dy / view.zoom - dy / zoom;
	view.zoom = zoom;
	changed();
}

function tileAt(px: number, py: number) {
	const x = Math.floor((px - canvas.clientWidth / 2) / view.zoom + view.x);
	const y = Math.floor((py - canvas.clientHeight / 2) / view.zoom + view.y);
	return { x, y, z: view.z };
}

function spawnAt(px: number, py: number) {
	const distance = ([x, y]: Spawn) => Math.hypot(screenX(x + 0.5) - px, screenY(y + 0.5) - py);
	const near = spawns.filter((s) => s[2] === view.z && distance(s) <= radius() + 2);
	return near.sort((a, b) => distance(a) - distance(b))[0];
}

function stepAt(px: number, py: number) {
	const distance = ({ x, y }: { x: number; y: number }) => Math.hypot(screenX(x + 0.5) - px, screenY(y + 0.5) - py);
	return [...stepEnds()].filter((s) => s.z === view.z && distance(s) <= STEP).sort((a, b) => distance(a) - distance(b))[0];
}

function describe(px: number, py: number) {
	const step = stepAt(px, py);
	if (step) {
		status.textContent = `${step.x}, ${step.y}, ${step.z} · ${step.text}`;
		return;
	}
	const spawn = spawnAt(px, py);
	const { x, y, z } = tileAt(px, py);
	const parts = [spawn ? `${spawn[0]}, ${spawn[1]}, ${z}` : `${x}, ${y}, ${z}`];
	if (spawn) parts.push(`${monsterBox.selectedOptions[0]!.text}: ${spawn[3]}, spawn time ${Math.round(spawn[4] / 6) / 10} min`);
	status.textContent = parts.join(' · ');
}

function saveAddress() {
	const values = new URLSearchParams();
	if (mark) {
		for (const key of ['x', 'y', 'z'] as const) values.set(key, String(mark[key]));
		values.set('zoom', String(Math.round(view.zoom * 100) / 100));
	}
	if (monsterBox.value) values.set('monster', monsterBox.value);
	if (questBox.value) values.set('quest', questBox.value);
	if (questBox.value && onlyPlace !== undefined) values.set('place', String(onlyPlace));
	history.replaceState(null, '', `${location.pathname}${values.size ? `?${values}` : ''}`);
}

async function showMonster(move: boolean) {
	const wanted = monsterBox.value;
	spawns = [];
	redraw();
	if (!wanted) return;
	try {
		const answer = await fetch(`${base}/map/spawns/${wanted}.json`);
		if (!answer.ok) throw new Error(answer.statusText);
		const data: { start: { x: number; y: number; z: number }; spawns: Spawn[] } = await answer.json();
		if (monsterBox.value !== wanted) return; // another one was chosen while this one loaded
		spawns = data.spawns;
		if (move) Object.assign(view, { x: data.start.x + 0.5, y: data.start.y + 0.5, z: data.start.z });
		changed();
	} catch {
		if (monsterBox.value === wanted) status.textContent = 'Could not load the spawns.';
	}
}

async function showQuest(move: boolean) {
	const wanted = questBox.value;
	goals = [];
	redraw();
	if (!wanted) return;
	try {
		const answer = await fetch(`${base}/map/quests/${wanted}.json`);
		if (!answer.ok) throw new Error(answer.statusText);
		const data: Goal[] = await answer.json();
		if (questBox.value !== wanted) return; // another one was chosen while this one loaded
		goals = data;
		const [x, y, z] = (shownGoals()[0] ?? goals[0]!).position;
		if (move) Object.assign(view, { x: x + 0.5, y: y + 0.5, z });
		changed();
	} catch {
		if (questBox.value === wanted) status.textContent = 'Could not load the routes.';
	}
}

// One finger or the mouse moves the map, two fingers zoom.
const fingers = new Map<number, { x: number; y: number }>();
let moved = 0;
const spread = () => {
	const [a, b] = [...fingers.values()];
	return Math.hypot(a!.x - b!.x, a!.y - b!.y);
};
canvas.addEventListener('pointerdown', (event) => {
	if (event.button !== 0) return;
	if (fingers.size === 0) moved = 0;
	fingers.set(event.pointerId, { x: event.offsetX, y: event.offsetY });
	canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener('pointermove', (event) => {
	const old = fingers.get(event.pointerId);
	if (!old) return describe(event.offsetX, event.offsetY);
	const [dx, dy] = [event.offsetX - old.x, event.offsetY - old.y];
	const before = fingers.size === 2 ? spread() : 0;
	fingers.set(event.pointerId, { x: event.offsetX, y: event.offsetY });
	moved += Math.abs(dx) + Math.abs(dy);
	view.x -= dx / view.zoom / fingers.size;
	view.y -= dy / view.zoom / fingers.size;
	if (before) {
		const [a, b] = [...fingers.values()];
		zoomBy(spread() / before, (a!.x + b!.x) / 2, (a!.y + b!.y) / 2);
	}
	changed();
});
canvas.addEventListener('pointerup', (event) => {
	if (!fingers.delete(event.pointerId) || fingers.size > 0 || moved > 5) return;
	const step = stepAt(event.offsetX, event.offsetY);
	if (step?.next) {
		const [x, y] = step.next.points[0]!;
		mark = { x, y, z: step.next.z };
		Object.assign(view, { x: x + 0.5, y: y + 0.5, z: mark.z });
		status.textContent = step.text;
		saveAddress();
		return changed();
	}
	const spawn = spawnAt(event.offsetX, event.offsetY);
	mark = spawn ? { x: spawn[0], y: spawn[1], z: spawn[2] } : tileAt(event.offsetX, event.offsetY);
	describe(event.offsetX, event.offsetY);
	saveAddress();
	redraw();
});
canvas.addEventListener('pointercancel', (event) => fingers.delete(event.pointerId));
canvas.addEventListener(
	'wheel',
	(event) => {
		event.preventDefault();
		// Some mice count in lines, not in pixels.
		const amount = event.deltaMode === WheelEvent.DOM_DELTA_PIXEL ? event.deltaY : event.deltaY * 33;
		zoomBy(2 ** clamp(-amount / 200, -1, 1), event.offsetX, event.offsetY);
	},
	{ passive: false },
);
canvas.addEventListener('keydown', (event) => {
	if (event.ctrlKey || event.metaKey || event.altKey) return;
	const step = 60 / view.zoom;
	const actions: Record<string, () => void> = {
		ArrowLeft: () => (view.x -= step),
		ArrowRight: () => (view.x += step),
		ArrowUp: () => (view.y -= step),
		ArrowDown: () => (view.y += step),
		PageUp: () => setFloor(view.z - 1),
		PageDown: () => setFloor(view.z + 1),
		'+': () => zoomBy(1.5),
		'-': () => zoomBy(1 / 1.5),
	};
	const action = actions[event.key];
	if (!action) return;
	event.preventDefault();
	action();
	changed();
});

get('up').addEventListener('click', () => setFloor(view.z - 1));
get('down').addEventListener('click', () => setFloor(view.z + 1));
get('in').addEventListener('click', () => zoomBy(1.5));
get('out').addEventListener('click', () => zoomBy(1 / 1.5));
floorBox.addEventListener('change', () => setFloor(Number(floorBox.value)));
othersBox.addEventListener('change', redraw);
monsterBox.addEventListener('change', () => {
	mark = undefined;
	status.textContent = '';
	saveAddress();
	void showMonster(true);
});
questBox.addEventListener('change', () => {
	mark = onlyPlace = undefined;
	status.textContent = '';
	saveAddress();
	void showQuest(true);
});
new ResizeObserver(redraw).observe(canvas);

monsterBox.value = address.get('monster') ?? '';
if (monsterBox.selectedIndex < 0) monsterBox.value = '';
questBox.value = address.get('quest') ?? '';
if (questBox.selectedIndex < 0) questBox.value = '';
if (mark) status.textContent = `${mark.x}, ${mark.y}, ${mark.z}`;
changed();
void showMonster(!mark && !questBox.value);
void showQuest(!mark);
