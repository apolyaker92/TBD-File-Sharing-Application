import { useCallback, useEffect, useState } from 'react'
import { call, onBackendEvent, type BackendEvent, type Connection, type Device, type Settings } from '@/api'
import { toast } from '@/components/ui/toast'

// Loads the device, connections and settings from Python, and keeps them in sync with backend events.
export function useBackend() {
    const [available, setAvailable] = useState(true)
    const [device, setDevice] = useState<Device | null>(null)
    const [connections, setConnections] = useState<Connection[]>([])
    const [settings, setSettings] = useState<Settings | null>(null)

    const refresh = useCallback(() => {
        const unavailable = () => setAvailable(false)
        call('get_device').then(setDevice, unavailable)
        call('list_connections').then(setConnections, unavailable)
    }, [])

    useEffect(() => {
        refresh()
        call('get_settings').then(setSettings, () => setAvailable(false))
    }, [refresh])

    useEffect(
        () =>
            onBackendEvent((event) => {
                refresh()
                notify(event)
            }),
        [refresh],
    )

    const setAutoAccept = useCallback(async (enabled: boolean) => {
        setSettings(await call('set_auto_accept', enabled))
    }, [])

    return { available, device, connections, setConnections, settings, setAutoAccept }
}

function notify(event: BackendEvent) {
    if (event.name === 'peer_connected' && event.incoming) {
        toast.add(
            event.contact_name
                ? { title: `${event.contact_name} connected` }
                : { title: 'Unknown device connected', description: event.short_id },
        )
    }

    if (event.name === 'peer_disconnected' && event.contact_name) {
        toast.add({ title: `${event.contact_name} went offline` })
    }
}
