import { ArrowLeftRightIcon } from 'lucide-react'
import PageHeader from '@/components/PageHeader'
import SectionLabel from '@/components/SectionLabel'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { formatBytes } from '@/lib/format'

interface TransferItem {
    transfer_id: string
    direction: 'send' | 'receive'
    peer_name: string
    file_name: string
    bytes_transferred: number
    total_bytes: number
    status: 'pending' | 'in_progress' | 'complete' | 'failed'
}

interface TransfersProps {
    transfers?: TransferItem[]
}

export default function Transfers({ transfers = [] }: TransfersProps) {
    return (
        <>
            <PageHeader title="Transfers" description="Files being sent and received." />
            <SectionLabel>Recent transfers</SectionLabel>
            {transfers.length === 0 ? (
                <Empty className="flex-none rounded-xl border">
                    <EmptyHeader>
                        <EmptyMedia variant="icon">
                            <ArrowLeftRightIcon />
                        </EmptyMedia>
                        <EmptyTitle>No transfers yet</EmptyTitle>
                        <EmptyDescription>Files you send or receive will show up here.</EmptyDescription>
                    </EmptyHeader>
                </Empty>
            ) : (
                <ul className="flex flex-col gap-4">
                    {transfers.map((transfer) => {
                        const progress =
                            transfer.total_bytes > 0
                                ? Math.min(
                                      100,
                                      Math.max(
                                          0,
                                          Math.round((transfer.bytes_transferred / transfer.total_bytes) * 100),
                                      ),
                                  )
                                : transfer.status === 'complete'
                                  ? 100
                                  : 0

                        return (
                            <li key={transfer.transfer_id} className="rounded-xl border p-4">
                                <div className="mb-2 flex justify-between gap-4">
                                    <span className="truncate">{transfer.file_name}</span>
                                    <span className="shrink-0 text-muted-foreground">
                                        {transfer.direction === 'send' ? 'To' : 'From'} {transfer.peer_name}
                                    </span>
                                </div>
                                <div
                                    role="progressbar"
                                    aria-label={`${transfer.file_name} to ${transfer.peer_name}`}
                                    aria-valuemin={0}
                                    aria-valuemax={100}
                                    aria-valuenow={progress}
                                    className="h-2 overflow-hidden rounded-full bg-muted"
                                >
                                    <div
                                        className="h-full bg-primary transition-[width]"
                                        style={{ width: `${progress}%` }}
                                    />
                                </div>
                                <p className="mt-2 text-sm text-muted-foreground">
                                    {formatBytes(transfer.bytes_transferred)} of {formatBytes(transfer.total_bytes)} ·{' '}
                                    {progress}% · {transfer.status.replace('_', ' ')}
                                </p>
                            </li>
                        )
                    })}
                </ul>
            )}
        </>
    )
}
