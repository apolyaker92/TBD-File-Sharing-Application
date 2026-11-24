import { ArrowLeftRightIcon } from 'lucide-react'
import PageHeader from '@/components/PageHeader'
import SectionLabel from '@/components/SectionLabel'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'

export default function Transfers() {
    return (
        <>
            <PageHeader title="Transfers" description="Files being sent and received." />
            {/* TODO: show real transfers: in progress, needs attention and completed, with their buttons (UI-06). */}
            <SectionLabel>In progress</SectionLabel>
            <Empty className="flex-none rounded-xl border">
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
