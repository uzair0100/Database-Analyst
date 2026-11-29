// How numbers, labels and dates are written on screen.

// columns whose numbers are names, not amounts: no thousand separators
const CODE_WORDS = ['id', 'year', 'zip', 'code', 'prefix', 'phone']

const words = (name) =>
  String(name).replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase().split(/[^a-z0-9]+/)

export const formatLabel = (name) => String(name).replaceAll('_', ' ')

// a column with any fraction shows 2 decimals in every cell, so figures line up
export const decimalColumns = (columns, rows) =>
  columns.map((_, i) => rows.some((row) => typeof row[i] === 'number' && !Number.isInteger(row[i])))

const MONTH_START = /^(\d{4})-(\d{2})(-01([T ]00:00(:00)?)?)?$/
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// axis labels for a time series: "Jan 2017" for monthly data, "2017" for yearly, else null
export function periodLabels(values, column) {
  const parts = values.map((value) => String(value).match(MONTH_START))
  if (parts.some((part) => !part)) return null
  const januaryOnly = parts.every((part) => part[2] === '01')
  const yearly = januaryOnly && (values.length > 1 || words(column).includes('year'))
  return parts.map(([, year, month]) => (yearly ? year : `${MONTHS[month - 1]} ${year}`))
}

export function formatValue(value, column = '', decimals = false) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') {
    if (words(column).some((word) => CODE_WORDS.includes(word))) return String(value)
    const digits = decimals || !Number.isInteger(value) ? 2 : 0
    return value.toLocaleString('en-US', {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    })
  }
  if (typeof value === 'object') return JSON.stringify(value)
  const text = String(value)
  const date = text.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/)
  if (date) return `${date[1]} ${date[2]}`
  if (text.includes('@') || text.includes('://')) return text // addresses keep underscores
  return formatLabel(text)
}

export const shorten = (text, length = 24) =>
  text.length > length ? `${text.slice(0, length - 1)}…` : text

export const maskPassword = (text) => text.replace(/(:\/\/[^:/@\s]+:)[^\s]*@/, '$1***@')
