import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import { motion } from 'framer-motion'
import { ChevronDown, Clock } from 'lucide-react'

const ThreatChart = ({ data, hours, onHoursChange, loading }) => {
  const timeRanges = [
    { value: 1, label: 'Last Hour' },
    { value: 6, label: 'Last 6 Hours' },
    { value: 24, label: 'Last 24 Hours' },
    { value: 168, label: 'Last 7 Days' },
    { value: 720, label: 'Last 30 Days' },
  ]
  const chartData = data || []

  const customTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white rounded-lg shadow-lg border border-beige-200 p-3">
          <p className="text-sm font-medium text-dark-900 mb-2">{label}</p>
          {payload.map((entry, index) => (
            <p key={index} className="text-sm flex items-center gap-2">
              <span 
                className="w-2 h-2 rounded-full" 
                style={{ backgroundColor: entry.color }}
              />
              <span className="text-dark-600">{entry.name}: </span>
              <span className="font-medium text-dark-900">{entry.value}</span>
            </p>
          ))}
        </div>
      )
    }
    return null
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: 0.3 }}
      className="glass-card p-6"
    >
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <div className="w-10 h-10 rounded-xl bg-primary-100 flex items-center justify-center">
            <Clock className="w-5 h-5 text-primary-600" />
          </div>
          <h3 className="text-lg font-semibold text-dark-900">Threat Activity</h3>
        </div>
        
        <div className="relative">
          <select
            value={hours}
            onChange={(e) => onHoursChange(Number(e.target.value))}
            className="appearance-none pl-4 pr-10 py-2 bg-beige-100 border border-beige-200 rounded-lg text-sm text-dark-900 focus:outline-none focus:ring-2 focus:ring-primary-500/30 focus:border-primary-500 cursor-pointer"
          >
            {timeRanges.map(range => (
              <option key={range.value} value={range.value}>{range.label}</option>
            ))}
          </select>
          <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-400 pointer-events-none" />
        </div>
      </div>

      <div className="h-72">
        {loading ? <p>Loading observations…</p> : chartData.length === 0 ? <p>No log data available.</p> : (
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E8E2D5" vertical={false} />
            <XAxis
              dataKey="time"
              stroke="#737A74"
              fontSize={12}
              tickLine={false}
              axisLine={false}
              minTickGap={30}
              tickFormatter={(value) => new Date(value).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit' })}
            />
            <YAxis
              stroke="#737A74"
              fontSize={12}
              tickLine={false}
              axisLine={false}
              tickFormatter={(value) => value >= 1000 ? `${(value/1000).toFixed(1)}k` : value}
            />
            <Tooltip content={customTooltip} />
            <Legend
              layout="horizontal"
              align="center"
              verticalAlign="bottom"
              iconType="circle"
              iconSize={8}
              formatter={(value) => value === 'alerts' ? 'Alerts' : 'Correlated Threats'}
              wrapperStyle={{ paddingTop: 10 }}
            />
            <Line
              type="monotone"
              dataKey="alerts"
              stroke="#67B86B"
              strokeWidth={2.5}
              dot={false}
              activeDot={{ r: 6, strokeWidth: 2 }}
              isAnimationActive={false}
              animationEasing="easeOut"
            />
          </LineChart>
        </ResponsiveContainer>)}
      </div>

      <p className="text-sm text-dark-500 mt-4">Hourly observed events. Legacy exports do not record correlation timestamps.</p>
    </motion.div>
  )
}

export default ThreatChart
