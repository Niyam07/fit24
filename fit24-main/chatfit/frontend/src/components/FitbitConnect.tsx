import { useState } from 'react'
import { Link as LinkIcon, RefreshCw, CheckCircle, Clock, X, User } from 'lucide-react'
import { format } from 'date-fns'

interface FitbitConnectProps {
  connected: boolean
  lastSync: string | null
  fitbitUser?: string | null
  onConnect: () => void
  onSync: () => void
  onDisconnect?: () => void
  isConnecting?: boolean
}

export default function FitbitConnect({ connected, lastSync, fitbitUser, onConnect, onSync, onDisconnect, isConnecting = false }: FitbitConnectProps) {
  const [isSyncing, setIsSyncing] = useState(false)

  const handleSync = async () => {
    setIsSyncing(true)
    try {
      await onSync()
    } finally {
      setTimeout(() => setIsSyncing(false), 1000)
    }
  }
  return (
    <div className="card-gradient rounded-xl shadow-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
            connected ? 'bg-green-500/10 dark:bg-green-500/20' : 'bg-gray-200 dark:bg-[#2d2d2d]'
          }`}>
            {connected ? (
              <CheckCircle className="w-6 h-6 text-green-500" />
            ) : (
              <LinkIcon className="w-6 h-6 text-gray-600 dark:text-gray-400" />
            )}
          </div>
          <div>
            <h3 className="font-semibold text-gray-900 dark:text-white">Fitbit</h3>
            <p className="text-xs text-gray-600 dark:text-gray-400">
              {connected ? 'Connected' : 'Not connected'}
            </p>
          </div>
        </div>
      </div>

      {connected ? (
        <div className="space-y-3">
          {fitbitUser && (
            <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400">
              <User className="w-4 h-4" />
              <span className="font-medium">{fitbitUser}</span>
            </div>
          )}
          {lastSync && (
            <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400">
              <Clock className="w-4 h-4" />
              <span>
                Last sync: {format(new Date(lastSync), 'h:mm a')}
              </span>
            </div>
          )}
          <div className="flex gap-2">
            <button
              onClick={handleSync}
              disabled={isSyncing}
              className="btn-secondary flex-1 flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${isSyncing ? 'animate-spin' : ''}`} />
              {isSyncing ? 'Syncing...' : 'Sync Data'}
            </button>
            {onDisconnect && (
              <button
                onClick={onDisconnect}
                className="btn-secondary px-3 flex items-center justify-center"
                title="Disconnect Fitbit"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      ) : (
        <button
          onClick={onConnect}
          disabled={isConnecting}
          className="btn-primary w-full flex items-center justify-center gap-2 disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${isConnecting ? 'animate-spin' : ''}`} />
          {isConnecting ? 'Connecting...' : 'Connect Fitbit'}
        </button>
      )}
    </div>
  )
}
