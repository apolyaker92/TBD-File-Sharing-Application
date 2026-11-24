import { useEffect, useRef, useState } from 'react'
import { FileIcon, PlusIcon, XIcon } from 'lucide-react'
import type { Connection } from '@/api'
import DropZone from '@/components/DropZone'
import PageHeader from '@/components/PageHeader'
import RecipientPicker from '@/components/RecipientPicker'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { formatBytes } from '@/lib/format'

const fileKey = (file: File) => `${file.name}:${file.size}:${file.lastModified}`

function recipientLabel(recipients: Connection[]) {
    if (recipients.length === 0) return 'No device chosen'
    if (recipients.length === 1) return `to ${recipients[0]!.name}`
    return `to ${recipients.length} devices`
}

interface SendProps {
    connections: Connection[]
    onAddConnection: () => void
}

export default function Send({ connections, onAddConnection }: SendProps) {
    const [files, setFiles] = useState<File[]>([])
    const [selected, setSelected] = useState<string[]>([])
    const inputRef = useRef<HTMLInputElement>(null)

    const recipients = connections.filter((c) => c.online && selected.includes(c.id))
    const totalSize = files.reduce((sum, file) => sum + file.size, 0)

    useEffect(() => {
        const block = (e: DragEvent) => e.preventDefault()
        window.addEventListener('dragover', block)
        window.addEventListener('drop', block)
        return () => {
            window.removeEventListener('dragover', block)
            window.removeEventListener('drop', block)
        }
    }, [])

    function addFiles(added: File[]) {
        setFiles((current) => {
            const seen = new Set(current.map(fileKey))
            const fresh = added.filter((file) => {
                const key = fileKey(file)
                if (seen.has(key)) return false
                seen.add(key)
                return true
            })
            return [...current, ...fresh]
        })
    }

    function removeFile(key: string) {
        setFiles((current) => current.filter((file) => fileKey(file) !== key))
    }

    const browse = () => inputRef.current?.click()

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
            <input
                ref={inputRef}
                type="file"
                multiple
                hidden
                onChange={(e) => {
                    addFiles([...(e.target.files ?? [])])
                    e.target.value = ''
                }}
            />
            <div className="flex flex-col gap-7">
                <DropZone onFiles={addFiles} onBrowse={browse} />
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
                                    {files.map((file) => {
                                        const key = fileKey(file)
                                        return (
                                            <li key={key} className="flex h-17 items-center gap-3 border-t">
                                                <FileIcon className="size-5 shrink-0 text-muted-foreground" />
                                                <span className="min-w-0 flex-1 truncate">{file.name}</span>
                                                <span className="text-muted-foreground tabular-nums">
                                                    {formatBytes(file.size)}
                                                </span>
                                                <Button
                                                    variant="ghost"
                                                    size="icon-sm"
                                                    onClick={() => removeFile(key)}
                                                    aria-label={`Remove ${file.name}`}
                                                    title="Remove"
                                                >
                                                    <XIcon />
                                                </Button>
                                            </li>
                                        )
                                    })}
                                </ul>
                            )}
                        </CardContent>
                        {files.length > 0 && (
                            <CardFooter className="justify-between gap-4 border-t">
                                <span className="text-sm text-muted-foreground">
                                    {files.length} {files.length === 1 ? 'file' : 'files'} · {formatBytes(totalSize)}
                                </span>
                                {/* TODO: send the files to the chosen devices and show progress per file (UC-03). */}
                                <Button disabled={recipients.length === 0}>Send</Button>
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
