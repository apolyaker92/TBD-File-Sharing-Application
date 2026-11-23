import { useState } from 'react'
import Button from '../components/Button'
import checkIcon from '../assets/icons/check-ok.svg'
import { call, type Connection, type VerifyFailure, type VerifySuccess } from '../api'

const errors: Record<VerifyFailure, string> = {
  invalid: 'This ID is invalid or could not be verified. The device was not saved. Check the ID and try again.',
  unreachable: 'Could not reach this device. Make sure it is online and running PunchDrop, then try again.',
  self: 'This is your own ID. Enter the ID of the other device.',
  offline: 'PunchDrop is not connected to the network yet. Wait a moment and try again.',
}

interface AddConnectionDialogProps {
  onCancel: () => void
  onSaved: (connections: Connection[]) => void
}

export default function AddConnectionDialog({ onCancel, onSaved }: AddConnectionDialogProps) {
  const [input, setInput] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [verified, setVerified] = useState<VerifySuccess | null>(null)
  const [nickname, setNickname] = useState('')

  async function verify() {
    if (busy || !input.trim()) return
    setBusy(true)
    setError(null)
    try {
      const result = await call('verify_device', input)
      if (result.ok) {
        setVerified(result)
        setNickname(result.existing_name ?? '')
      } else {
        setError(errors[result.reason])
      }
    } finally {
      setBusy(false)
    }
  }

  async function save() {
    if (!verified) return
    const connections = await call('save_connection', verified.id, nickname)
    onSaved(connections)
  }

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && !busy && onCancel()}>
      {verified ? (
        <div className="dialog">
          <p className="dialog-title">Connection verified</p>
          <div className="verified-tag">
            <img className="icon" src={checkIcon} width="14" height="14" alt="" />
            <p className="caption-medium">Identity verified · {verified.status}</p>
          </div>
          <div className="field">
            <p className="caption-medium muted">Public-key ID</p>
            <input className="input mono" value={verified.short_id} title={verified.id} readOnly />
          </div>
          <div className="field">
            <p className="caption-medium muted">Nickname</p>
            <input
              className="input"
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && save()}
              autoFocus
            />
            <p className="caption muted">Choose a name you will recognize. It is only shown on this device.</p>
          </div>
          <div className="dialog-actions">
            <Button variant="secondary" onClick={onCancel}>Cancel</Button>
            <Button onClick={save}>Save connection</Button>
          </div>
        </div>
      ) : (
        <div className="dialog">
          <p className="dialog-title">Add connection</p>
          <p className="body muted">
            Enter the public-key ID of the other device. Both devices must be online and running PunchDrop.
          </p>
          <div className="field">
            <p className="caption-medium muted">Public-key ID</p>
            <input
              className={`input mono ${error ? 'error' : ''}`}
              value={input}
              onChange={(e) => {
                setInput(e.target.value)
                setError(null)
              }}
              onKeyDown={(e) => e.key === 'Enter' && verify()}
              spellCheck={false}
              disabled={busy}
              autoFocus
            />
            {error && <p className="caption error-text">{error}</p>}
          </div>
          <div className="dialog-links">
            {/* TODO: scan a QR code that holds the other device's ticket. */}
            <Button variant="link">Scan QR code</Button>
            {/* TODO: short word code pairing with SPAKE2 (needs a way to look up the code). */}
            <Button variant="link">Enter short code</Button>
          </div>
          <div className="dialog-actions">
            <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
            <Button onClick={verify} disabled={busy || !input.trim()}>
              {busy ? 'Connecting…' : 'Verify and connect'}
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
