import Button from '../components/Button.jsx'
import CopyText from '../components/CopyText.jsx'

function CopyField({ label, value }) {
  return (
    <div className="field">
      <p className="caption-medium muted">{label}</p>
      <div className="copy-row">
        <input className="input mono" value={value} readOnly onFocus={(e) => e.target.select()} />
        <CopyText value={value} className="btn secondary regular">Copy</CopyText>
      </div>
    </div>
  )
}

export default function ShareDialog({ device, onClose }) {
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog">
        <p className="dialog-title">Share my ID</p>
        <CopyField label="Public-key ID" value={device.id} />
        {device.ticket && <CopyField label="Connection ticket" value={device.ticket} />}
        <div className="dialog-actions">
          <Button onClick={onClose}>Done</Button>
        </div>
      </div>
    </div>
  )
}
