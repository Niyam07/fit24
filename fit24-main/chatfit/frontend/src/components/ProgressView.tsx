import { useState } from 'react'
import { Calendar } from 'lucide-react'

interface ProgressViewProps {
  userId: string
}

export default function ProgressView({ userId: _userId }: ProgressViewProps) {
  const [days, setDays] = useState(30)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="card-gradient rounded-2xl shadow-xl p-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-gray-200 dark:bg-[#2d2d2d] rounded-xl flex items-center justify-center">
              <Calendar className="w-7 h-7 text-gray-700 dark:text-gray-300" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Progress Overview</h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">Track your health journey</p>
            </div>
          </div>

          <div className="flex gap-2">
            {[7, 14, 30].map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`px-4 py-2 rounded-lg font-medium transition-all ${
                  days === d
                    ? 'bg-gray-900 dark:bg-white text-white dark:text-gray-900 shadow-md'
                    : 'bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 border border-gray-300 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700'
                }`}
              >
                {d}d
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Content Area - Your friend can add components here */}
      <div className="card-gradient rounded-2xl shadow-xl p-6">
        <div className="text-center py-12">
          <p className="text-gray-600 dark:text-gray-400">
            Progress data for the last {days} days will be displayed here.
          </p>
          <p className="text-sm text-gray-500 dark:text-gray-500 mt-2">
            Your friend can add charts, graphs, or chat history here.
          </p>
        </div>
      </div>
    </div>
  )
}
