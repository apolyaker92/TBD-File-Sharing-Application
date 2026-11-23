import { ArrowLeftRightIcon } from 'lucide-react'
import PageHeader from '@/components/PageHeader'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'

export default function Transfers() {
    return (
        <>
            <PageHeader title="Transfers" description="Files being sent and received." />
            {/* TODO: show real transfers: in progress, needs attention and completed, with their buttons (UI-06). */}
            <p className="pb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">In progress</p>
            <Empty className="flex-none border">
                <EmptyHeader>
                    <EmptyMedia variant="icon">
                        <ArrowLeftRightIcon />
                    </EmptyMedia>
                    <EmptyTitle>No transfers yet</EmptyTitle>
                    <EmptyDescription>Files you send or receive will show up here.</EmptyDescription>
                </EmptyHeader>
            </Empty>
        </>
    )
}
