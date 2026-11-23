import Button from '../components/Button'
import type { Connection, DeviceKind } from '../api'
import CopyText from '../components/CopyText'
import smartphoneIcon from '../assets/icons/smartphone.svg'
import laptopIcon from '../assets/icons/laptop.svg'
import desktopIcon from '../assets/icons/monitor-device.svg'
import onlineDot from '../assets/icons/dot-online.svg'
import offlineDot from '../assets/icons/dot-offline.svg'

const kindIcons: Record<DeviceKind, string> = { phone: smartphoneIcon, laptop: laptopIcon, desktop: desktopIcon }

interface ConnectionsProps {
  connections: Connection[]
  onAddConnection: () => void
}

export default function Connections({ connections, onAddConnection }: ConnectionsProps) {
  return (
    <>
      <div className="header">
        <div className="heading">
          <p className="title">Connections</p>
          {/* TODO: drag a file onto a device to send it (UI-01b, then the Send file dialog in UI-05). */}
          <p className="small muted">Trusted devices. Drag a file onto one to send it.</p>
        </div>
        <Button icon onClick={onAddConnection}>Add connection</Button>
      </div>
      <div className="eyebrow-wrap">
        <p className="eyebrow">{connections.length} {connections.length === 1 ? 'device' : 'devices'}</p>
      </div>
      <div className="list">
        {connections.length === 0 && (
          <div className="empty">
            <p className="caption muted">No trusted devices yet</p>
          </div>
        )}
        {connections.map((c) => (
          <div className="row" key={c.id}>
            <img className="icon" src={kindIcons[c.kind] ?? desktopIcon} width="16" height="16" alt="" />
            <div className="row-info">
              <div className="name-line">
                <p className="label">{c.name}</p>
                <CopyText value={c.id} className="mono-small muted">{c.short_id}</CopyText>
              </div>
              <div className="status">
                <img className="icon" src={c.online ? onlineDot : offlineDot} width="7" height="7" alt="" />
                <p className="caption muted">{c.online ? 'Online' : 'Offline'} · {c.status}</p>
              </div>
            </div>
            {/* TODO: open Manage connection: rename and delete (UI-04, UI-04b). */}
            <Button variant="link">Manage</Button>
          </div>
        ))}
      </div>
    </>
  )
}
