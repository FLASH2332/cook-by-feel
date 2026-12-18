// Demo-mode mistake rescue: a few canned options (the real ones come from backend/andaaz/rescue.py), in English.
import type { RescueOption, RescueResult } from '../types'

const o = (id: string, text: string, why: string, caution: string, suits: string, needs_stove: boolean, minutes: number | null, milk = false) =>
  ({ option: { id, text, why, caution, suits, needs_stove, minutes } as RescueOption, milk })

const CANNED: Record<string, { label: string; words: RegExp; options: ReturnType<typeof o>[] }> = {
  salty: { label: 'too salty', words: /salt/i, options: [
    o('salty.dilute', 'Add a little hot water at a time and simmer, tasting after each splash.', 'More liquid spreads the same salt over more food.', 'Simmer a little longer to thicken it again.', 'gravy, dal, sambar', true, 5),
    o('salty.base', 'Make more of the plain, unsalted base (plain rice, dal or vegetables) and mix it in.', 'The extra unsalted food shares the salt.', '', 'rice dishes, dal, pongal', true, 15),
    o('salty.curd', 'Stir in a spoon of plain curd and taste.', 'Curd softens salty food.', 'Add off the heat so it does not split.', 'gravy, rice', false, 2, true)] },
  sweet: { label: 'too sweet', words: /sweet|sugar|jaggery/i, options: [
    o('sweet.base', 'Add more of the unsweetened base (plain cooked rice or dal) in small amounts.', 'More unsweetened food shares the sugar.', 'Warm it first; taste after each addition.', 'pongal, kesari, payasam', true, 10),
    o('sweet.salt_lemon', 'Add a tiny pinch of salt and a few drops of lemon, tasting each time.', 'Salt and sourness make sweetness feel lighter.', 'A pinch only.', 'any sweet dish', false, 2)] },
  spicy: { label: 'too spicy', words: /spic|chil+i|hot/i, options: [
    o('spicy.coconut', 'Stir in grated coconut or a little coconut milk.', 'Fat and coconut soften the heat.', 'Add little by little and taste.', 'gravy, kootu, poriyal', true, 5),
    o('spicy.curd', 'Stir in plain curd off the heat.', 'Milk fat binds the chilli heat.', 'Stir well to avoid splitting.', 'gravy, dal, rice', false, 2, true)] },
  runny: { label: 'too runny', words: /runny|watery|thin/i, options: [
    o('runny.simmer', 'Simmer uncovered on medium heat, stirring now and then, until it thickens.', 'Water cooks off and the gravy thickens.', 'Stir so it does not catch; salt gets stronger as it reduces.', 'gravy, dal, sambar', true, 10),
    o('runny.mash', 'Mash a few cooked pieces of dal or vegetables against the side of the pot and stir them in.', 'Mashed starch thickens the liquid.', '', 'dal, sambar, kootu', true, 3)] },
  burnt: { label: 'burnt', words: /burn/i, options: [
    o('burnt.transfer', 'Switch the heat off. Do not scrape the bottom. Spoon the unburnt top into a clean pot.', 'Stirring spreads the burnt taste.', 'If the whole dish tastes burnt it cannot be fixed. Let the hot pot cool before handling.', 'gravy, dal, rice, pongal', false, 5)] },
}

export function demoRescue(problem: string, allergic: boolean): RescueResult {
  const hit = Object.entries(CANNED).filter(([, c]) => c.words.test(problem))
  const all = (hit.length ? hit : Object.entries(CANNED)).flatMap(([, c]) => c.options)
  const keep = (x: ReturnType<typeof o>) => !(allergic && x.milk)
  return {
    problems: hit.map(([id, c]) => ({ id, label: c.label })),
    options: all.filter(keep).slice(0, 3).map((x) => x.option),
    filtered: all.filter((x) => !keep(x)).map((x) => ({ id: x.option.id, do: x.option.text, why: 'Uses milk, which is an allergen in this recipe.' })),
    note: 'Taste and add a little at a time: you can always add more, you cannot take it out.',
    disclosure: "Suggestion, not from Paati's video.",
    safety: [],
  }
}
