import { useState } from 'react'
import { PlusIcon } from 'lucide-react'
import { call, type AddFailure, type Connection } from '@/api'
import { Button } from '@/components/ui/button'
import {
    Dialog,
    DialogClose,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
    DialogTrigger,
} from '@/components/ui/dialog'
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

const errors: Record<AddFailure, string> = {
    invalid: 'This ID is not valid. Check it and try again.',
    self: 'This is your own ID. Enter the ID of the other device.',
}

interface AddConnectionDialogProps {
    onSaved: (connections: Connection[]) => void
}

export default function AddConnectionDialog({ onSaved }: AddConnectionDialogProps) {
    const [open, setOpen] = useState(false)

    return (
        <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger render={<Button size="lg" className="gap-2 px-4 has-data-[icon=inline-start]:pl-4" />}>
                <PlusIcon data-icon="inline-start" />
                Add connection
            </DialogTrigger>
            <DialogContent className="sm:max-w-md">
                <AddConnectionForm
                    onSaved={(connections) => {
                        setOpen(false)
                        onSaved(connections)
                    }}
                />
            </DialogContent>
        </Dialog>
    )
}

// Rendered inside DialogContent, so it unmounts when the dialog closes and starts fresh next time.
function AddConnectionForm({ onSaved }: AddConnectionDialogProps) {
    const [input, setInput] = useState('')
    const [nickname, setNickname] = useState('')
    const [error, setError] = useState<string | null>(null)

    async function add() {
        if (!input.trim()) return
        const result = await call('add_connection', input, nickname)
        if (result.ok) {
            onSaved(result.connections)
        } else {
            setError(errors[result.reason])
        }
    }

    return (
        <>
            <DialogHeader>
                <DialogTitle>Add connection</DialogTitle>
                <DialogDescription>
                    Enter the other device's ID. It gets a request to accept, and if it is offline the request is sent
                    when it comes online.
                </DialogDescription>
            </DialogHeader>
            <FieldGroup>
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
                        onKeyDown={(e) => e.key === 'Enter' && add()}
                        aria-invalid={error ? true : undefined}
                        spellCheck={false}
                        autoFocus
                    />
                    <FieldError>{error}</FieldError>
                </Field>
                <Field>
                    <FieldLabel htmlFor="nickname">Nickname (optional)</FieldLabel>
                    <Input
                        id="nickname"
                        value={nickname}
                        onChange={(e) => setNickname(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && add()}
                    />
                    <FieldDescription>
                        Only shown on this device. Leave it empty to use the name the other device sends.
                    </FieldDescription>
                </Field>
            </FieldGroup>
            {/* TODO: pair by scanning a QR code of the other device's ticket, or with a short word code (SPAKE2). */}
            <DialogFooter>
                <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
                <Button onClick={add} disabled={!input.trim()}>
                    Send request
                </Button>
            </DialogFooter>
        </>
    )
}
