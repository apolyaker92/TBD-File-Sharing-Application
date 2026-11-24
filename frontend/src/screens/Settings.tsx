import type { Settings as SettingsData } from '@/api'
import PageHeader from '@/components/PageHeader'
import { Button } from '@/components/ui/button'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'
import { Switch } from '@/components/ui/switch'

interface SettingsProps {
    settings: SettingsData
    onAutoAcceptChange: (enabled: boolean) => void
}

export default function Settings({ settings, onAutoAcceptChange }: SettingsProps) {
    return (
        <>
            <PageHeader title="Settings" description="Control how PunchDrop handles incoming files." />
            <ItemGroup className="gap-6">
                <Item variant="outline" className="rounded-xl p-6">
                    <ItemContent>
                        <ItemTitle>Automatically accept transfers from trusted devices</ItemTitle>
                        <ItemDescription>
                            Files download in the background without asking. You are notified of every transfer.
                        </ItemDescription>
                    </ItemContent>
                    <ItemActions>
                        <Switch
                            checked={settings.auto_accept}
                            onCheckedChange={(checked) => onAutoAcceptChange(checked)}
                            aria-label="Automatically accept transfers"
                        />
                    </ItemActions>
                </Item>
                <Item variant="outline" className="rounded-xl p-6">
                    <ItemContent>
                        <ItemTitle>Save received files to</ItemTitle>
                        <ItemDescription className="font-mono">{settings.save_dir}</ItemDescription>
                    </ItemContent>
                    <ItemActions>
                        {/* TODO: open a folder picker for the save location. */}
                        <Button variant="outline" size="sm">
                            Change
                        </Button>
                    </ItemActions>
                </Item>
            </ItemGroup>
        </>
    )
}
