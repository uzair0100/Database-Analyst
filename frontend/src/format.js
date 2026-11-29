// How numbers, labels and dates are written on screen.

// columns whose numbers are names, not amounts: no thousand separators
const CODE_WORDS = ['id', 'year', 'zip', 'code', 'prefix', 'phone']

const words = (name) =>
  String(name).replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase().split(/[^a-z0-9]+/)

export const formatLabel = (name) => String(name).replaceAll('_', ' ')

export function formatValue(value, column = '') {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') {
    if (words(column).some((word) => CODE_WORDS.includes(word))) return String(value)
    return value.toLocaleString('en-US', { maximumFractionDigits: 2 })
  }
  if (typeof value === 'object') return JSON.stringify(value)
  const text = String(value)
  const date = text.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/)
  if (date) return `${date[1]} ${date[2]}`
  if (text.includes('@') || text.includes('://')) return text // addresses keep underscores
  return formatLabel(text)
}

export const shorten = (text, length = 22) =>
  text.length > length ? `${text.slice(0, length - 1)}…` : text

export const maskPassword = (text) => text.replace(/(:\/\/[^:/@\s]+:)[^\s]*@/, '$1***@')
