import Button from './Button'
import type { Device, NodeStatus } from '../api'
import CopyText from './CopyText'
import connectionsActive from '../assets/icons/monitor.svg'
import connectionsIcon from '../assets/icons/nav-monitor.svg'
import transfersIcon from '../assets/icons/arrow-left-right.svg'
import transfersActive from '../assets/icons/nav-transfers-active.svg'
import settingsIcon from '../assets/icons/sliders-horizontal.svg'
import settingsActive from '../assets/icons/nav-settings-active.svg'
import lockIcon from '../assets/icons/lock.svg'
import onlineDot from '../assets/icons/dot-online.svg'
import offlineDot from '../assets/icons/dot-offline.svg'

export type Page = 'connections' | 'transfers' | 'settings'

const pages: { id: Page; label: string; icon: string; activeIcon: string }[] = [
    { id: 'connections', label: 'Connections', icon: connectionsIcon, activeIcon: connectionsActive },
    { id: 'transfers', label: 'Transfers', icon: transfersIcon, activeIcon: transfersActive },
    { id: 'settings', label: 'Settings', icon: settingsIcon, activeIcon: settingsActive },
]

const statusText: Record<NodeStatus, string> = { starting: 'Starting network…', online: 'Online', error: 'Offline', stopped: 'Offline' }

interface SidebarProps {
    page: Page
    onNavigate: (page: Page) => void
    device: Device | null
    onShare: () => void
}

export default function Sidebar({ page, onNavigate, device, onShare }: SidebarProps) {
    return (
        <aside className="sidebar">
            <div className="brand">
                {/* TODO: replace with the PunchDrop logo. */}
                <div className="logo-placeholder caption muted">placeholder</div>
                <p className="brand-name">PunchDrop</p>
            </div>
            <nav className="nav">
                {pages.map((p) => (
                    <button
                        key={p.id}
                        type="button"
                        className={`nav-item label ${page === p.id ? 'active' : ''}`}
                        onClick={() => onNavigate(p.id)}
                    >
                        <img className="icon" src={page === p.id ? p.activeIcon : p.icon} width="16" height="16" alt="" />
                        {p.label}
                    </button>
                ))}
            </nav>
            <div className="this-device">
                <p className="label">{device?.name ?? '…'}</p>
                {device && (
                    <CopyText value={device.id} className="mono-small muted">{device.short_id}</CopyText>
                )}
                <div className="status">
                    <img className="icon" src={device?.status === 'online' ? onlineDot : offlineDot} width="7" height="7" alt="" />
                    <p className="caption muted">{device ? statusText[device.status] : '…'}</p>
                </div>
                <div className="key-note">
                    <img className="icon" src={lockIcon} width="12" height="12" alt="" />
                    <p className="caption muted">Key in system keychain</p>
                </div>
                <div className="share-link">
                    <Button variant="link" onClick={onShare} disabled={!device}>Share my ID</Button>
                </div>
            </div>
        </aside>
    )
}
