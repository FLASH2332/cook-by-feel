// Demo pantry result: what the backend would return for a shelf photo, matched against the demo library.
import type { PantryResult } from '../types'

export const demoPantry: PantryResult = {
  found: [
    { name: 'raw rice', local_name: 'Ponni raw rice', canonical: 'rice', confidence: 'sure' },
    { name: 'moong dal', local_name: 'பாசிப்பருப்பு', canonical: 'moong dal', confidence: 'sure' },
    { name: 'ghee', local_name: 'நெய்', canonical: 'ghee', confidence: 'sure' },
    { name: 'cardamom', local_name: null, canonical: 'cardamom', confidence: 'likely' },
    { name: 'black pepper', local_name: 'milagu', canonical: 'black pepper', confidence: 'likely' },
    { name: 'brown block', local_name: null, canonical: 'brown block', confidence: 'unsure' },
  ],
  matches: [
    { recipeId: 'demo-pongal', title: 'Sakkarai pongal', coverage: 0.67, missing: ['jaggery', 'cashew'] },
  ],
  variations: [
    { title: 'Ven pongal from the same pot', why: 'No jaggery on the shelf, so cook it savoury with pepper and ghee.',
      uses: ['rice', 'moong dal', 'ghee', 'black pepper'], flagged: false, outside: [] },
    { title: 'Sakkarai pongal without cashews', why: 'Keep the recipe and skip the cashews; buy jaggery first.',
      uses: ['rice', 'moong dal', 'jaggery', 'ghee', 'cardamom'], flagged: false, outside: [] },
    { title: 'Coconut pongal', why: 'Grated coconut instead of cashews for crunch.',
      uses: ['rice', 'moong dal', 'coconut', 'ghee'], flagged: true, outside: ['coconut'] },
  ],
}
