import { useState } from 'react'
import type { GroupMode, SearchResult } from '../../types/result'
import { groupByShot, groupByVideo } from '../../utils/groupResults'
import ResultModal from '../ResultModal/ResultModal'
import GroupList from './GroupList'
import ResultCard from './ResultCard'
import './ResultGrid.css'

const GROUP_OPTIONS: { value: GroupMode; label: string }[] = [
    { value: 'none', label: 'Không gom' },
    { value: 'video', label: 'Theo video' },
    { value: 'shot', label: 'Theo shot' },
]

type ResultGridProps = {
    results: SearchResult[]
}

function ResultGrid({ results }: ResultGridProps) {
    const [selected, setSelected] = useState<SearchResult | null>(null)
    const [groupMode, setGroupMode] = useState<GroupMode>('none')

    function renderResults() {
        if (groupMode === 'none') {
            return (
                <div className="result-grid">
                    {results.map((result) => (
                        <ResultCard
                            key={`${result.video_id}_${result.keyframe_index}`}
                            result={result}
                            onSelect={() => setSelected(result)}
                        />
                    ))}
                </div>
            )
        }

        const groups = groupMode === 'video' ? groupByVideo(results) : groupByShot(results)

        return <GroupList groups={groups} onSelect={setSelected} />
    }

    return (
        <>
            <div className="result-toolbar">
                <p>Số kết quả: {results.length}</p>

                <div className="group-options">
                    <span>Gom:</span>

                    {GROUP_OPTIONS.map((option) => (
                        <button
                            key={option.value}
                            type="button"
                            className={
                                option.value === groupMode ? 'group-button active' : 'group-button'
                            }
                            onClick={() => setGroupMode(option.value)}
                        >
                            {option.label}
                        </button>
                    ))}
                </div>
            </div>

            {renderResults()}

            {selected && <ResultModal result={selected} onClose={() => setSelected(null)} />}
        </>
    )
}

export default ResultGrid
