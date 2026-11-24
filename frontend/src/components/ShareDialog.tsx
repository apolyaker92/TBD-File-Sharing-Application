import { useRef } from 'react'
import type { Device } from '@/api'
import CopyText from '@/components/CopyText'
import { Button } from '@/components/ui/button'
import {
    Dialog,
    DialogClose,
    DialogContent,
    DialogFooter,
    DialogHeader,
    DialogTitle,
    DialogTrigger,
} from '@/components/ui/dialog'
import { Field, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

function CopyField({ id, label, value }: { id: string; label: string; value: string }) {
    return (
        <Field>
            <FieldLabel htmlFor={id}>{label}</FieldLabel>
            <div className="flex gap-2">
                <Input id={id} className="font-mono" value={value} readOnly onFocus={(e) => e.target.select()} />
                <CopyText value={value} variant="outline" size="default">
                    Copy
                </CopyText>
            </div>
        </Field>
    )
}

export default function ShareDialog({ device }: { device: Device | null }) {
    const doneRef = useRef<HTMLButtonElement>(null)

    return (
        <Dialog>
            <DialogTrigger render={<Button variant="link" className="h-auto px-0" />} disabled={!device}>
                Share my ID
            </DialogTrigger>
            <DialogContent className="sm:max-w-md" initialFocus={doneRef}>
                <DialogHeader>
                    <DialogTitle>Share my ID</DialogTitle>
                </DialogHeader>
                {device && (
                    <FieldGroup>
                        <CopyField id="share-id" label="Public-key ID" value={device.id} />
                        {device.ticket && (
                            <CopyField id="share-ticket" label="Connection ticket" value={device.ticket} />
                        )}
                    </FieldGroup>
                )}
                <DialogFooter>
                    <DialogClose ref={doneRef} render={<Button />}>
                        Done
                    </DialogClose>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    )
}
