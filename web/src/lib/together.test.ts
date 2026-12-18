import { describe, expect, it } from 'vitest'
import { feast } from '../demo/feast'
import { forDish, splitDishes } from './dishes'
import { isPassive, schedule } from './together'

const SERVE = new Date('2027-01-15T07:00:00Z')
const t = (iso: string) => new Date(iso).getTime()
const dishes = splitDishes(feast)

describe('dishes', () => {
  it('splits the demo feast and narrows to one dish', () => {
    expect(dishes.map((d) => d.steps.length)).toEqual([7, 2, 3])
    const vadai = forDish(feast, 'vadai')
    expect(vadai.title).toBe('Medu vadai')
    expect(vadai.ingredients.map((i) => i.id)).toEqual(['salt', 'urad', 'oil'])
    expect(vadai.allergens).toEqual([])  // ghee and cashews are in the pongals, not the vadai
    expect(forDish(feast, null)).toBe(feast)
  })
})

describe('cook together', () => {
  it('detects waiting steps', () => {
    expect(dishes[0].steps.filter(isPassive).map((s) => s.id)).toEqual(['s2', 's3'])
    expect(isPassive(dishes[2].steps[0])).toBe(true) // soak 120 min
  })

  it('one cook: hands never overlap, passive steps do, all done by serve time', () => {
    const plan = schedule(dishes, SERVE, [{ name: 'Meena' }])
    const hands = plan.timeline.filter((p) => !p.passive).sort((a, b) => t(a.start_at) - t(b.start_at))
    hands.slice(1).forEach((p, n) => expect(t(hands[n].end_at)).toBeLessThanOrEqual(t(p.start_at)))
    expect(plan.timeline.every((p) => t(p.end_at) <= SERVE.getTime())).toBe(true)
    expect(plan.dishes.some((d) => t(d.ready_at) === SERVE.getTime())).toBe(true)
  })

  it('beginners never get a step with a safety warning; nobody able is an error', () => {
    const plan = schedule(dishes, SERVE, [{ name: 'Kavya', beginner: true }, { name: 'Paati' }])
    expect(plan.timeline.find((p) => p.step_id === 'm3')!.helper).toBe('Paati')
    expect(() => schedule(dishes, SERVE, [{ name: 'Kavya', beginner: true }])).toThrow(/safety/)
  })
})
