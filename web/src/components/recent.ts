// Recipes this device has opened, newest first: the Planner's list to pick from (demo and real mode).
export interface Recent { id: string; title: string }

const KEY = 'andaaz-recent'
const MAX = 12

export const loadRecent = (): Recent[] => JSON.parse(localStorage.getItem(KEY) ?? '[]')
export const remember = (r: Recent) =>
  localStorage.setItem(KEY, JSON.stringify([r, ...loadRecent().filter((x) => x.id !== r.id)].slice(0, MAX)))
