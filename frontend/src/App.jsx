import { useCallback, useEffect, useState } from 'react'
import Sidebar from './components/Sidebar.jsx'
import Connections from './screens/Connections.jsx'
import AddConnectionDialog from './screens/AddConnectionDialog.jsx'
import ShareDialog from './screens/ShareDialog.jsx'
import Transfers from './screens/Transfers.jsx'
import Settings from './screens/Settings.jsx'
import { call, onBackendEvent } from './api.js'

export default function App() {
  const [page, setPage] = useState('connections')
  const [device, setDevice] = useState(null)
  const [connections, setConnections] = useState([])
  const [settings, setSettings] = useState({ auto_accept: false, save_dir: 'Downloads' })
  const [dialog, setDialog] = useState(null)
  const [toast, setToast] = useState(null)
  const [noBackend, setNoBackend] = useState(false)

  const refresh = useCallback(() => {
    call('get_device').then(setDevice, () => setNoBackend(true))
    call('list_connections').then(setConnections, () => setNoBackend(true))
  }, [])

  useEffect(() => {
    refresh()
    call('get_settings').then(setSettings, () => setNoBackend(true))
  }, [refresh])

  useEffect(
    () =>
      onBackendEvent((event) => {
        refresh()
        if (event.name === 'peer_connected' && event.incoming) {
          setToast(
            event.contact_name
              ? { title: `${event.contact_name} connected` }
              : { title: 'Unknown device connected', message: event.short_id },
          )
        }
        if (event.name === 'peer_disconnected' && event.contact_name) {
          setToast({ title: `${event.contact_name} went offline` })
        }
      }),
    [refresh],
  )

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(null), 4000)
    return () => clearTimeout(timer)
  }, [toast])

  async function toggleAutoAccept() {
    setSettings(await call('set_auto_accept', !settings.auto_accept))
  }

  if (noBackend) {
    return (
      <div className="no-backend">
        <p className="title">PunchDrop</p>
        <p className="body muted">Open this inside the PunchDrop app.</p>
      </div>
    )
  }

  return (
    <div className="window">
      <Sidebar page={page} onNavigate={setPage} device={device} onShare={() => setDialog('share')} />
      <main className="main">
        {page === 'connections' && (
          <Connections connections={connections} onAddConnection={() => setDialog('add')} />
        )}
        {page === 'transfers' && <Transfers />}
        {page === 'settings' && <Settings settings={settings} onToggleAutoAccept={toggleAutoAccept} />}
      </main>
      {dialog === 'add' && (
        <AddConnectionDialog
          onCancel={() => setDialog(null)}
          onSaved={(updated) => {
            setConnections(updated)
            setDialog(null)
          }}
        />
      )}
      {dialog === 'share' && device && <ShareDialog device={device} onClose={() => setDialog(null)} />}
{/* TODO: incoming transfer request dialog (UI-07) and transfer progress notifications (UI-08). */}
      {toast && (
        <div className="toasts">
          <div className="toast">
            <p className="label">{toast.title}</p>
            {toast.message && <p className="mono-small muted">{toast.message}</p>}
          </div>
        </div>
      )}
    </div>
  )
}
