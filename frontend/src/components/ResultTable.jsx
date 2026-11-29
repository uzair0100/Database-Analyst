// The rows as a table: first 10, with a toggle to show all.
import { useState } from 'react'
import { decimalColumns, formatLabel, formatValue } from '../format.js'

const FIRST = 10

export default function ResultTable({ result }) {
  const [all, setAll] = useState(false)
  const { columns, rows, row_count: count } = result
  if (columns.length === 0) return null
  const shown = all ? rows : rows.slice(0, FIRST)
  const decimals = decimalColumns(columns, rows)

  return (
    <div>
      <div className="table-box">
        <table>
          <thead>
            <tr>{columns.map((name, i) => <th key={i}>{formatLabel(name)}</th>)}</tr>
          </thead>
          <tbody>
            {shown.map((row, r) => (
              <tr key={r}>
                {row.map((value, i) => (
                  <td key={i} className={typeof value === 'number' ? 'number' : undefined}>
                    {formatValue(value, columns[i], decimals[i])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        {count.toLocaleString('en-US')} {count === 1 ? 'row' : 'rows'}
        {count >= 1000 && ' (the limit)'}
        {rows.length > FIRST && (
          <button className="link" onClick={() => setAll(!all)}>
            {all ? `Show first ${FIRST}` : `Show all ${rows.length.toLocaleString('en-US')} rows`}
          </button>
        )}
      </p>
    </div>
  )
}
