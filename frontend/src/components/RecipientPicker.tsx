import type { Connection } from '@/api'
import StatusDot from '@/components/StatusDot'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { kindIcons } from '@/lib/devices'

interface RecipientPickerProps {
    connections: Connection[]
    selected: string[]
    onSelectedChange: (ids: string[]) => void
    onAddConnection: () => void
}

export default function RecipientPicker({
    connections,
    selected,
    onSelectedChange,
    onAddConnection,
}: RecipientPickerProps) {
    function toggle(id: string, checked: boolean) {
        onSelectedChange(checked ? [...selected, id] : selected.filter((s) => s !== id))
    }

    return (
        <Card>
            <CardHeader>
                <CardTitle>Send to</CardTitle>
                <CardDescription>Choose which trusted devices get the files.</CardDescription>
            </CardHeader>
            <CardContent className="gap-1">
                {connections.length === 0 ? (
                    <div className="flex flex-col items-start gap-1 text-sm text-muted-foreground">
                        No trusted devices yet.
                        <Button variant="link" className="h-auto px-0" onClick={onAddConnection}>
                            Add a connection
                        </Button>
                    </div>
                ) : (
                    connections.map((connection) => {
                        const Icon = kindIcons[connection.kind]
                        return (
                            <label
                                key={connection.id}
                                className="-mx-2 flex items-center gap-3 rounded-md px-2 py-2 hover:bg-muted has-disabled:pointer-events-none has-disabled:opacity-50"
                            >
                                <Checkbox
                                    checked={connection.online && selected.includes(connection.id)}
                                    disabled={!connection.online}
                                    onCheckedChange={(checked) => toggle(connection.id, checked)}
                                    className="data-checked:border-brand data-checked:bg-brand data-checked:text-brand-foreground dark:data-checked:bg-brand"
                                />
                                <Icon className="size-4 text-muted-foreground" />
                                <span className="min-w-0 flex-1 truncate text-sm">{connection.name}</span>
                                <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                                    <StatusDot online={connection.online} />
                                    {connection.online ? 'Online' : 'Offline'}
                                </span>
                            </label>
                        )
                    })
                )}
            </CardContent>
        </Card>
    )
}
