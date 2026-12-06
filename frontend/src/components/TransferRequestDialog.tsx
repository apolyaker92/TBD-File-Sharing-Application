import { call, type TransferRequest } from '@/api'
import { Button } from '@/components/ui/button'
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from '@/components/ui/dialog'
import { formatBytes } from '@/lib/format'

const SHOWN_FILES = 5

interface TransferRequestDialogProps {
    // Offers waiting for an answer. The dialog shows the oldest one.
    requests: TransferRequest[]
}

export default function TransferRequestDialog({ requests }: TransferRequestDialogProps) {
    const request = requests.at(0)

    function answer(accept: boolean) {
        if (request) void call('answer_transfer', request.id, accept)
    }

    const count = request?.files.length ?? 0
    const hidden = count - SHOWN_FILES

    return (
        <Dialog open={request !== undefined} onOpenChange={(open) => !open && answer(false)}>
            {request && (
                <DialogContent className="sm:max-w-md">
                    <DialogHeader>
                        <DialogTitle>{request.peer_name} wants to send you files</DialogTitle>
                        <DialogDescription>
                            <span className="font-mono">{request.peer_short_id}</span> · {count}{' '}
                            {count === 1 ? 'file' : 'files'} · {formatBytes(request.total_bytes)}
                        </DialogDescription>
                    </DialogHeader>
                    <ul className="text-sm break-all">
                        {request.files.slice(0, SHOWN_FILES).map((name, index) => (
                            <li key={index}>{name}</li>
                        ))}
                        {hidden > 0 && <li className="text-muted-foreground">and {hidden} more</li>}
                    </ul>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => answer(false)}>
                            Decline
                        </Button>
                        <Button onClick={() => answer(true)}>Accept</Button>
                    </DialogFooter>
                </DialogContent>
            )}
        </Dialog>
    )
}
