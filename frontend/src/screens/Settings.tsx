import Button from '../components/Button'
import type { Settings as SettingsData } from '../api'

interface SettingsProps {
  settings: SettingsData
  onToggleAutoAccept: () => void
}

export default function Settings({ settings, onToggleAutoAccept }: SettingsProps) {
  return (
    <>
      <div className="header spaced">
        <div className="heading">
          <p className="title">Settings</p>
          <p className="small muted">Control how PunchDrop handles incoming files.</p>
        </div>
      </div>
      <div className="list">
        <div className="settings-row">
          <div className="row-details">
            <p className="label">Automatically accept transfers from trusted devices</p>
            <p className="caption muted">Files download in the background without asking. You are notified of every transfer.</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={settings.auto_accept}
            aria-label="Automatically accept transfers"
            className={`toggle ${settings.auto_accept ? 'on' : ''}`}
            onClick={onToggleAutoAccept}
          />
        </div>
        <div className="settings-row">
          <div className="row-details">
            <p className="label">Save received files to</p>
            <p className="mono-small muted">{settings.save_dir}</p>
          </div>
          {/* TODO: open a folder picker for the save location. */}
          <Button variant="secondary" size="small">Change</Button>
        </div>
      </div>
    </>
  )
}
