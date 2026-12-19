import { describe, expect, it } from 'vitest'
import { addressed, matchFast, yesNo } from './fastPath'

describe('matchFast', () => {
  it.each([
    ['next', [{ type: 'goto_step', to: 'next' }]],
    ['agla', [{ type: 'goto_step', to: 'next' }]],
    ['go back', [{ type: 'goto_step', to: 'back' }]],
    ['repeat that', [{ type: 'read_step' }]],
    ['read it again', [{ type: 'read_step' }]],
    ['go to step 4', [{ type: 'goto_step', to: 4 }]],
    ['चरण ३', [{ type: 'goto_step', to: 3 }]],
    ['back to the ingredients', [{ type: 'goto_step', to: 'ingredients' }]],
    ['show the ingredients', [{ type: 'show', panel: 'ingredients' }]],
    ['ingredients', [{ type: 'show', panel: 'ingredients' }]],
    ['saman dikhao', [{ type: 'show', panel: 'ingredients' }]],
    ['பொருட்கள் காட்டு', [{ type: 'show', panel: 'ingredients' }]],
    ['show me the swaps', [{ type: 'show', panel: 'swaps' }]],
    ['close the panel', [{ type: 'show', panel: 'none' }]],
    ['play the video', [{ type: 'video', op: 'play' }]],
    ['video chalao', [{ type: 'video', op: 'play' }]],
    ['pause the video', [{ type: 'video', op: 'pause' }]],
    ['show me how', [{ type: 'video', op: 'replay' }]],
    ['start a 5 minute timer for rice', [{ type: 'timer', op: 'start', minutes: 5, name: 'rice' }]],
    ['set timer for ten minutes', [{ type: 'timer', op: 'start', minutes: 10 }]],
    ['dal timer 12 minutes', [{ type: 'timer', op: 'start', minutes: 12, name: 'dal' }]],
    ['chawal ke liye paanch minute ka timer', [{ type: 'timer', op: 'start', minutes: 5, name: 'chawal' }]],
    ['pause timer', [{ type: 'timer', op: 'pause' }]],
    ['pause the dal timer', [{ type: 'timer', op: 'pause', name: 'dal' }]],
    ['stop the timer', [{ type: 'timer', op: 'pause' }]],
    ['resume the rice timer', [{ type: 'timer', op: 'resume', name: 'rice' }]],
    ['reset dal timer', [{ type: 'timer', op: 'reset', name: 'dal' }]],
    ['cancel the tea timer', [{ type: 'timer', op: 'cancel', name: 'tea' }]],
    ['timer roko', [{ type: 'timer', op: 'pause' }]],
    ['टाइमर शुरू करो', [{ type: 'timer', op: 'start' }]],
    ['start timer', [{ type: 'timer', op: 'start' }]],
    ['add 2 minutes to the dal timer', [{ type: 'timer', op: 'add_time', minutes: 2, name: 'dal' }]],
    ['add five more minutes', [{ type: 'timer', op: 'add_time', minutes: 5 }]],
    ['do minute aur', [{ type: 'timer', op: 'add_time', minutes: 2 }]],
    ['switch to hindi', [{ type: 'set_language', lang: 'hi' }]],
    ['tamil la pesu', [{ type: 'set_language', lang: 'ta' }]],
    ['be quiet', [{ type: 'stop_speaking' }]],
    ['open feedback', [{ type: 'feedback', open: true }]],
    ['replan', [{ type: 'replan', reason: 'cook asked' }]],
  ])('%s', (said, actions) => expect(matchFast(said)).toEqual(actions))

  it('leaves questions and long sentences to the model', () => {
    expect(matchFast("what's next?")).toBeNull()
    expect(matchFast('how long should I keep the timer')).toBeNull()
    expect(matchFast("I'll stop for a bit and then do the next step")).toBeNull()
    expect(matchFast('the rice looks a bit dry')).toBeNull()
  })
})

describe('what is not a complete command goes to the model', () => {
  it.each(['start a timer I want to boil eggs', 'start a timer to boil eggs', 'set a timer for boiling eggs',
    'show me how to use a cooker', 'show me how to fry the onions', 'pause the timer for a bit while I check', 'टाइमर लगाओ अंडा उबालने के लिए'])('%s', (said) =>
    expect(matchFast(said)).toBeNull())

  it('still takes plain commands in three languages', () => {
    expect(matchFast('start a timer')).toEqual([{ type: 'timer', op: 'start' }])
    expect(matchFast('start the dal timer please')).toEqual([{ type: 'timer', op: 'start', name: 'dal' }])
    expect(matchFast('show me how')).toEqual([{ type: 'video', op: 'replay' }])
    expect(matchFast('timer shuru karo')).toEqual([{ type: 'timer', op: 'start' }])
    expect(matchFast('टाइमर शुरू करो')).toEqual([{ type: 'timer', op: 'start' }])
    expect(matchFast('டைமர் வை')).toEqual([{ type: 'timer', op: 'start' }])
  })
})

describe('yesNo', () => {
  it.each([['yes', true], ['haan kar do', true], ['சரி', true], ['do it anyway', true],
    ['no', false], ['nahi rehne do', false], ['keep it', false], ['the rice is boiling', null]])('%s', (s, v) => expect(yesNo(s)).toBe(v))
})

describe('addressed', () => {
  it('sends questions, wake words and cooking talk; not chatter', () => {
    for (const s of ['chef, I need more time', 'kitna namak?', 'guests at 7', 'it is burning', 'என்ன செய்வது'])
      expect(addressed(s), s).toBe(true)
    for (const s of ['call me back later mom', 'haha that is funny']) expect(addressed(s), s).toBe(false)
  })

  it('a missing ingredient or a doubt is for the sous-chef, in three languages', () => {
    for (const s of ["I don't have jaggery", 'I ran out of ghee', 'can I use honey instead of sugar', 'is it ok if I skip the cashews',
      'show me how to use a cooker', 'ghee nahi hai', 'गुड़ नहीं है', 'நெய் இல்லை', 'sakkarai theernthu pochu', 'चीनी की जगह शहद चलेगा'])
      expect(addressed(s), s).toBe(true)
  })
})
