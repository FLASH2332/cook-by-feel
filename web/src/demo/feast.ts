// Second demo recipe: one made-up video with three dishes, to show dish tabs and "Cook together". Demo data only.
import type { Recipe } from '../types'
import { amt, ing, pongal, step } from './pongal'

const sweet = pongal.steps.map((s) => ({ ...s, start_s: s.start_s / 2, end_s: s.end_s / 2 }))

export const feast: Recipe = {
  ...pongal,
  id: 'demo-feast',
  title: 'Pongal morning: three dishes',
  servings: 6,
  ingredients: [
    ...pongal.ingredients,
    ing({ id: 'pepper', name: 'black pepper', local_names: ['milagu'], category: 'spice', role: 'heat',
      amount: amt({ phrase: 'oru spoon', phrase_key: 'spoon', count: 1, min: 5, max: 7, unit: 'g', source: 'code',
        metric_min: 5, metric_max: 7, metric_unit: 'g', confidence: 0.6 }) }),
    ing({ id: 'cumin', name: 'cumin', local_names: ['jeeragam'], category: 'spice', role: 'aroma',
      amount: amt({ phrase: 'konjam', phrase_key: 'a_little', min: 2, max: 4, unit: 'g', source: 'code',
        metric_min: 2, metric_max: 4, metric_unit: 'g', confidence: 0.4 }) }),
    ing({ id: 'urad', name: 'urad dal', local_names: ['ulundhu'], category: 'staple', role: 'body of the vadai',
      amount: amt({ phrase: '1 cup', phrase_key: 'exact', min: 1, max: 1, unit: 'cup', source: 'speech',
        quote: 'oru cup ulundhu', metric_min: 200, metric_max: 200, metric_unit: 'g', confidence: 0.9 }) }),
    ing({ id: 'oil', name: 'oil for frying', local_names: ['ennai'], category: 'fat', role: 'frying',
      amount: amt({ phrase: 'pori ennai', phrase_key: null, source: 'video', confidence: 0.3 }) }),
  ],
  steps: [
    ...sweet,
    step({ id: 'v1', start_s: 120, end_s: 140, text_en: 'Pressure cook rice and moong dal with water for ven pongal.',
      ingredient_ids: ['rice', 'dal', 'water'],
      cues: [{ kind: 'whistle', text_en: '4 whistles', text_hi: '4 सीटी', text_ta: '4 விசில்', count: 4 }] }),
    step({ id: 'v2', start_s: 140, end_s: 160, text_en: 'Fry pepper and cumin in ghee and pour over the mashed pongal.',
      ingredient_ids: ['ghee', 'pepper', 'cumin', 'salt'], duration_min: 4, duration_source: 'video' }),
    step({ id: 'm1', start_s: 160, end_s: 175, text_en: 'Soak the urad dal.', ingredient_ids: ['urad'],
      duration_min: 120, duration_source: 'said', quote: 'rendu mani neram oora vechu' }),
    step({ id: 'm2', start_s: 175, end_s: 200, text_en: 'Grind the urad dal to a fluffy batter with a little salt.',
      ingredient_ids: ['urad', 'salt'], duration_min: 15, duration_source: 'video' }),
    step({ id: 'm3', start_s: 200, end_s: 240, text_en: 'Shape the vadai and fry in hot oil until golden.',
      ingredient_ids: ['oil'], duration_min: 20, duration_source: 'video',
      safety: ['Hot oil: slide the vadai in gently, away from you; keep children away.'],
      cues: [{ kind: 'look', text_en: 'Deep golden', text_hi: 'गहरा सुनहरा', text_ta: 'பொன்னிறம்', count: null }] }),
  ],
  prep_ahead: [],
  dishes: [
    { id: 'sweet', title: 'Sakkarai pongal', step_ids: sweet.map((s) => s.id),
      ingredient_ids: ['rice', 'dal', 'jaggery', 'ghee', 'cashew', 'cardamom', 'salt', 'water'] },
    { id: 'ven', title: 'Ven pongal', step_ids: ['v1', 'v2'], ingredient_ids: ['rice', 'dal', 'water', 'ghee', 'pepper', 'cumin', 'salt'] },
    { id: 'vadai', title: 'Medu vadai', step_ids: ['m1', 'm2', 'm3'], ingredient_ids: ['urad', 'salt', 'oil'] },
  ],
}
