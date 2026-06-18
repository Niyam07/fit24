import { Activity, Heart, Moon, Smile } from 'lucide-react'

interface MetricsPanelProps {
  steps: number | null
  heartRate: number | null
  sleep: number | null
  mood: string | null
}

export default function MetricsPanel({ steps, heartRate, sleep, mood }: MetricsPanelProps) {
  const metrics = [
    {
      icon: Activity,
      label: 'Steps',
      value: steps !== null ? steps.toLocaleString() : '--',
      iconColor: 'text-green-400',
    },
    {
      icon: Heart,
      label: 'Heart Rate',
      value: heartRate !== null ? `${heartRate} bpm` : '--',
      iconColor: 'text-red-400',
    },
    {
      icon: Moon,
      label: 'Sleep',
      value: sleep !== null ? `${(sleep / 60).toFixed(1)}h` : '--',
      iconColor: 'text-purple-400',
    },
    {
      icon: Smile,
      label: 'Mood',
      value: mood || '--',
      iconColor: 'text-yellow-400',
    },
  ]

  return (
    <div className="card-gradient rounded-xl shadow-lg p-6">
      <h3 className="font-semibold text-gray-900 dark:text-white mb-4">Today's Metrics</h3>
      <div className="space-y-3">
        {metrics.map((metric, index) => (
          <div
            key={index}
            className="flex items-center gap-3 p-3 rounded-lg bg-gray-100 dark:bg-[#2d2d2d] border border-gray-200 dark:border-[#3d3d3d] hover:bg-gray-200 dark:hover:bg-[#3d3d3d] transition-colors"
          >
            <div className="w-10 h-10 rounded-lg bg-gray-200 dark:bg-[#3d3d3d] flex items-center justify-center">
              <metric.icon className={`w-5 h-5 ${metric.iconColor}`} />
            </div>
            <div className="flex-1">
              <p className="text-xs text-gray-600 dark:text-gray-400">{metric.label}</p>
              <p className="text-lg font-semibold text-gray-900 dark:text-white">{metric.value}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
