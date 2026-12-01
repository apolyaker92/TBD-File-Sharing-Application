import { call, type Connection } from '@/api'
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

interface RemoveConnectionDialogProps {
    connection: Connection
    onRemoved: (connections: Connection[]) => void
}

export default function RemoveConnectionDialog({ connection, onRemoved }: RemoveConnectionDialogProps) {
    async function remove() {
        onRemoved(await call('remove_connection', connection.id))
    }

    return (
        <Dialog>
            <DialogTrigger render={<Button variant="outline" size="sm" />}>Remove</DialogTrigger>
            <DialogContent className="sm:max-w-md">
                <DialogHeader>
                    <DialogTitle>Remove {connection.name}?</DialogTitle>
                    <DialogDescription>
                        It will no longer be a trusted device, and it can't send you files until you add it again.
                    </DialogDescription>
                </DialogHeader>
                <DialogFooter>
                    <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
                    <DialogClose render={<Button variant="destructive" />} onClick={remove}>
                        Remove
                    </DialogClose>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    )
}
