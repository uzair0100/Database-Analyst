// Draws the result the way the backend chose: a big number, a line or bars.
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { formatLabel, formatValue, periodLabels, shorten } from '../format.js'

const COLOR = '#2563eb'

function chartData({ columns, rows, x, x_extra: extra, y, chart_type: type }) {
  const at = (name) => columns.indexOf(name)
  let ordered = rows
  // time runs left to right (only for values that sort correctly: dates and numbers)
  if (type === 'line' && rows.every((row) => /^\d/.test(String(row[at(x)])))) {
    ordered = [...rows].sort((a, b) =>
      String(a[at(x)]).localeCompare(String(b[at(x)]), 'en', { numeric: true }))
  }
  const periods = type === 'line' ? periodLabels(ordered.map((row) => row[at(x)]), x) : null
  return ordered.map((row, i) => ({
    label: periods?.[i]
      ?? [x, extra].filter(Boolean).map((name) => formatValue(row[at(name)], name)).join(' '),
    value: row[at(y)],
  }))
}

// an axis label cut at 24 characters; hovering it shows the whole text
function Label({ x, y, payload, anchor, dy }) {
  const full = String(payload.value)
  return (
    <text x={x} y={y} dy={dy} textAnchor={anchor} fill="#4b5563">
      <title>{full}</title>
      {shorten(full)}
    </text>
  )
}

export default function ResultChart({ result }) {
  const { chart_type: type, y, horizontal, rows } = result
  if (type === 'number') {
    return (
      <div className="stat">
        <span className="stat-value">{formatValue(rows[0][0], y)}</span>
        <span className="muted">{formatLabel(y)}</span>
      </div>
    )
  }
  if (type !== 'line' && type !== 'bar') return null

  const data = chartData(result)
  const tooltip = <Tooltip formatter={(value) => [formatValue(value, y), formatLabel(y)]} />
  const number = (value) => value.toLocaleString('en-US')
  const grid = <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
  const height = type === 'bar' && horizontal ? Math.max(200, data.length * 32 + 40) : 300

  return (
    <figure className="chart">
      <figcaption>{formatLabel(y)} by {formatLabel(result.x)}</figcaption>
      <ResponsiveContainer width="100%" height={height}>
        {type === 'line' ? (
          <LineChart data={data} margin={{ left: 24, right: 16 }}>
            {grid}
            <XAxis dataKey="label" minTickGap={24} />
            <YAxis tickFormatter={number} />
            {tooltip}
            <Line dataKey="value" stroke={COLOR} strokeWidth={2} isAnimationActive={false} />
          </LineChart>
        ) : horizontal ? (
          <BarChart data={data} layout="vertical" margin={{ left: 8, right: 24 }}>
            {grid}
            <XAxis type="number" tickFormatter={number} />
            <YAxis type="category" dataKey="label" width={180} interval={0}
              tick={<Label anchor="end" dy={4} />} />
            {tooltip}
            <Bar dataKey="value" fill={COLOR} isAnimationActive={false} />
          </BarChart>
        ) : (
          <BarChart data={data} margin={{ left: 24, right: 16 }}>
            {grid}
            <XAxis dataKey="label" tick={<Label anchor="middle" dy={12} />} />
            <YAxis tickFormatter={number} />
            {tooltip}
            <Bar dataKey="value" fill={COLOR} maxBarSize={64} isAnimationActive={false} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </figure>
  )
}
