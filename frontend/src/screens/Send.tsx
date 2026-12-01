import { useEffect, useState } from 'react'
import { FileIcon, PlusIcon, XIcon } from 'lucide-react'
import { call, onBackendEvent, type Connection, type PickedFile } from '@/api'
import DropZone from '@/components/DropZone'
import PageHeader from '@/components/PageHeader'
import RecipientPicker from '@/components/RecipientPicker'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { formatBytes } from '@/lib/format'

function recipientLabel(recipients: Connection[]) {
    if (recipients.length === 0) return 'No device chosen'
    if (recipients.length === 1) return `to ${recipients[0]!.name}`
    return `to ${recipients.length} devices`
}

interface SendProps {
    connections: Connection[]
    onAddConnection: () => void
    onSent: () => void
}

export default function Send({ connections, onAddConnection, onSent }: SendProps) {
    const [files, setFiles] = useState<PickedFile[]>([])
    const [selected, setSelected] = useState<string[]>([])
    const [sending, setSending] = useState(false)

    const recipients = connections.filter((c) => c.online && selected.includes(c.id))
    const totalSize = files.reduce((sum, file) => sum + file.size, 0)

    // Python reads dropped files, because the page can't see where they live on disk.
    useEffect(
        () =>
            onBackendEvent((event) => {
                if (event.name === 'files_dropped') addFiles(event.files)
            }),
        [],
    )

    useEffect(() => {
        const block = (e: DragEvent) => e.preventDefault()
        window.addEventListener('dragover', block)
        window.addEventListener('drop', block)
        return () => {
            window.removeEventListener('dragover', block)
            window.removeEventListener('drop', block)
        }
    }, [])

    function addFiles(added: PickedFile[]) {
        setFiles((current) => {
            const seen = new Set(current.map((file) => file.path))
            const fresh = added.filter((file) => {
                if (seen.has(file.path)) return false
                seen.add(file.path)
                return true
            })
            return [...current, ...fresh]
        })
    }

    function removeFile(path: string) {
        setFiles((current) => current.filter((file) => file.path !== path))
    }

    const browse = () => {
        call('pick_files').then(addFiles, () => {})
    }

    async function send() {
        setSending(true)
        try {
            const paths = files.map((file) => file.path)
            await Promise.all(recipients.map((recipient) => call('send_files', recipient.id, paths)))
            setFiles([])
            onSent()
        } finally {
            setSending(false)
        }
    }

    return (
        <>
            <PageHeader
                title="Send"
                description="Peer-to-peer. Nothing is stored on a server."
                action={
                    <Button size="lg" className="gap-2 px-4 has-data-[icon=inline-start]:pl-4" onClick={browse}>
                        <PlusIcon data-icon="inline-start" />
                        New transfer
                    </Button>
                }
            />
            <div className="flex flex-col gap-7">
                <DropZone onBrowse={browse} />
                <div className="grid items-start gap-6 lg:grid-cols-[7fr_4fr]">
                    <Card className="gap-4">
                        <CardHeader>
                            <CardTitle>Transfers</CardTitle>
                            <CardAction className="self-center text-sm text-muted-foreground">
                                {recipientLabel(recipients)}
                            </CardAction>
                        </CardHeader>
                        <CardContent>
                            {files.length === 0 ? (
                                <p className="border-t pt-6 text-sm text-muted-foreground">No files added yet.</p>
                            ) : (
                                <ul className="flex flex-col">
                                    {files.map((file) => (
                                        <li key={file.path} className="flex h-17 items-center gap-3 border-t">
                                            <FileIcon className="size-5 shrink-0 text-muted-foreground" />
                                            <span className="min-w-0 flex-1 truncate">{file.name}</span>
                                            <span className="text-muted-foreground tabular-nums">
                                                {formatBytes(file.size)}
                                            </span>
                                            <Button
                                                variant="ghost"
                                                size="icon-sm"
                                                onClick={() => removeFile(file.path)}
                                                aria-label={`Remove ${file.name}`}
                                                title="Remove"
                                            >
                                                <XIcon />
                                            </Button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </CardContent>
                        {files.length > 0 && (
                            <CardFooter className="justify-between gap-4 border-t">
                                <span className="text-sm text-muted-foreground">
                                    {files.length} {files.length === 1 ? 'file' : 'files'} · {formatBytes(totalSize)}
                                </span>
                                <Button disabled={recipients.length === 0 || sending} onClick={send}>
                                    Send
                                </Button>
                            </CardFooter>
                        )}
                    </Card>
                    <RecipientPicker
                        connections={connections}
                        selected={selected}
                        onSelectedChange={setSelected}
                        onAddConnection={onAddConnection}
                    />
                </div>
            </div>
        </>
    )
}
