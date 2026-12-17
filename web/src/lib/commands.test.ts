import { describe, expect, it } from 'vitest'
import { matchCommand } from './commands'

describe('matchCommand', () => {
  it.each([
    ['Next', 'next'], ['okay next step', 'next'], ['agla', 'next'], ['अगला', 'next'], ['அடுத்து', 'next'],
    ['go back', 'back'], ['peeche', 'back'], ['முன்னாடி', 'back'],
    ['repeat that', 'repeat'], ['phir se', 'repeat'], ['फिर से बोलो', 'repeat'],
    ['start timer', 'start_timer'], ['Start the timer.', 'start_timer'], ['टाइमर शुरू करो', 'start_timer'],
    ['stop', 'stop'], ['ruko', 'stop'], ['நிறுத்து', 'stop'],
  ])('%s -> %s', (said, cmd) => expect(matchCommand(said)).toBe(cmd))

  it('ignores chatter and partial words', () => {
    expect(matchCommand('the rice looks good')).toBeNull()
    expect(matchCommand('my backpack')).toBeNull()
    expect(matchCommand('nextdoor')).toBeNull()
  })
})
