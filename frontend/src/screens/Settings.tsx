import type { Settings as SettingsData } from '@/api'
import PageHeader from '@/components/PageHeader'
import { Button } from '@/components/ui/button'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'

interface SettingsProps {
    settings: SettingsData
}

export default function Settings({ settings }: SettingsProps) {
    return (
        <>
            <PageHeader title="Settings" description="Control how PunchDrop handles incoming files." />
            <ItemGroup className="gap-6">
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
