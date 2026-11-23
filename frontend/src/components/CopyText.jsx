import { useState } from 'react'
import { call } from '../api.js'

export default function CopyText({ value, children, className = '' }) {
  const [copied, setCopied] = useState(false)

  async function copy() {
    if (await call('copy_text', value)) {
      setCopied(true)
      setTimeout(() => setCopied(false), 1200)
    }
  }

  return (
    <button type="button" className={`copy-text ${className}`} onClick={copy} title={`${value}\nClick to copy`}>
      {copied ? 'Copied' : children}
    </button>
  )
}
