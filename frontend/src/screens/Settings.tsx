import { call, type Settings as SettingsData } from '@/api'
import PageHeader from '@/components/PageHeader'
import { Button } from '@/components/ui/button'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'

interface SettingsProps {
    settings: SettingsData
    onSettingsChange: (settings: SettingsData) => void
}

export default function Settings({ settings, onSettingsChange }: SettingsProps) {
    async function changeFolder() {
        onSettingsChange(await call('pick_save_folder'))
    }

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
                        <Button variant="outline" size="sm" onClick={changeFolder}>
                            Change
                        </Button>
                    </ItemActions>
                </Item>
            </ItemGroup>
        </>
    )
}
