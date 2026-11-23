import { useState } from 'react'
import { CheckIcon } from 'lucide-react'
import { call, type Connection, type VerifyFailure, type VerifySuccess } from '@/api'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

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
        onSaved(await call('save_connection', verified.id, nickname))
    }

    return (
        <Dialog open onOpenChange={(open) => !open && !busy && onCancel()}>
            <DialogContent className="sm:max-w-md">
                {verified ? (
                    <>
                        <DialogHeader>
                            <DialogTitle>Connection verified</DialogTitle>
                            <DialogDescription>
                                <Badge variant="secondary">
                                    <CheckIcon data-icon="inline-start" />
                                    Identity verified · {verified.status}
                                </Badge>
                            </DialogDescription>
                        </DialogHeader>
                        <FieldGroup>
                            <Field>
                                <FieldLabel htmlFor="device-id">Public-key ID</FieldLabel>
                                <Input
                                    id="device-id"
                                    className="font-mono"
                                    value={verified.short_id}
                                    title={verified.id}
                                    readOnly
                                />
                            </Field>
                            <Field>
                                <FieldLabel htmlFor="nickname">Nickname</FieldLabel>
                                <Input
                                    id="nickname"
                                    value={nickname}
                                    onChange={(e) => setNickname(e.target.value)}
                                    onKeyDown={(e) => e.key === 'Enter' && save()}
                                    autoFocus
                                />
                                <FieldDescription>
                                    Choose a name you will recognize. It is only shown on this device.
                                </FieldDescription>
                            </Field>
                        </FieldGroup>
                        <DialogFooter>
                            <Button variant="outline" onClick={onCancel}>
                                Cancel
                            </Button>
                            <Button onClick={save}>Save connection</Button>
                        </DialogFooter>
                    </>
                ) : (
                    <>
                        <DialogHeader>
                            <DialogTitle>Add connection</DialogTitle>
                            <DialogDescription>
                                Enter the public-key ID of the other device. Both devices must be online and running
                                PunchDrop.
                            </DialogDescription>
                        </DialogHeader>
                        <Field data-invalid={error ? true : undefined}>
                            <FieldLabel htmlFor="public-key">Public-key ID</FieldLabel>
                            <Input
                                id="public-key"
                                className="font-mono"
                                value={input}
                                onChange={(e) => {
                                    setInput(e.target.value)
                                    setError(null)
                                }}
                                onKeyDown={(e) => e.key === 'Enter' && verify()}
                                aria-invalid={error ? true : undefined}
                                spellCheck={false}
                                disabled={busy}
                                autoFocus
                            />
                            <FieldError>{error}</FieldError>
                        </Field>
                        <div className="flex gap-1">
                            {/* TODO: scan a QR code that holds the other device's ticket. */}
                            <Button variant="link" size="sm" className="px-0">
                                Scan QR code
                            </Button>
                            <span className="self-center text-muted-foreground">·</span>
                            {/* TODO: short word code pairing with SPAKE2 (needs a way to look up the code). */}
                            <Button variant="link" size="sm" className="px-0">
                                Enter short code
                            </Button>
                        </div>
                        <DialogFooter>
                            <Button variant="outline" onClick={onCancel} disabled={busy}>
                                Cancel
                            </Button>
                            <Button onClick={verify} disabled={busy || !input.trim()}>
                                {busy ? 'Connecting…' : 'Verify and connect'}
                            </Button>
                        </DialogFooter>
                    </>
                )}
            </DialogContent>
        </Dialog>
    )
}
