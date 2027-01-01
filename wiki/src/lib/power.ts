// Also used in the browser, so it must not load the spells.
export type Power = { min: number; max: number; kind: string; element?: string; atLeast?: number; atMost?: number; timesLevel?: number };

/** The lowest and highest result, as Player:computeDamage, computeHealing and computeSkillDamage in functions.lua. */
export function result(p: Power, level: number, magicLevel: number) {
	const sum = Math.min(p.atMost ?? Infinity, Math.max(p.atLeast ?? 0, 2 * level + 3 * magicLevel));
	const [min, max] = [p.min, p.max].map((percent) => {
		const value = Math.floor((sum * percent * (p.timesLevel ? level / p.timesLevel : 1)) / 100);
		// Burning does 10 damage a hit.
		return p.kind === 'over time' && p.element === 'fire' ? Math.floor(value / 10) * 10 : value;
	});
	return min === max ? `${max}` : `${min}–${max}`;
}

/** The attack of a weapon in each fight mode, as Weapons::getMaxWeaponDamage in weapons.cpp with useClassicCombatFormulas. */
const fightModes = {
	attack: (attack: number) => attack + Math.floor((2 * attack) / 10),
	balanced: (attack: number) => attack,
	defence: (attack: number) => attack - Math.floor((4 * attack) / 10),
};
export type FightMode = keyof typeof fightModes;

/** The lowest and highest damage of a shot or throw that hits. The server multiplies by the average of two rolls from 0 to 99. */
export const weaponResult = (attack: number, skill: number, mode: FightMode) =>
	`0–${Math.floor(((5 * skill + 50) * fightModes[mode](attack) * 99) / 10000)}`;
