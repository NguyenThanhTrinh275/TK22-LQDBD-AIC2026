import { useState } from 'react'
import type { SearchResult } from '../../types/result'
import { groupByVideo } from '../../utils/groupByVideo'
import ResultModal from '../ResultModal/ResultModal'
import ResultCard from './ResultCard'
import VideoGroupList from './VideoGroupList'
import './ResultGrid.css'

type ResultGridProps = {
    results: SearchResult[]
}

function ResultGrid({ results }: ResultGridProps) {
    const [selected, setSelected] = useState<SearchResult | null>(null)
    const [isGrouped, setIsGrouped] = useState(false)

    return (
        <>
            <div className="result-toolbar">
                <p>Số kết quả: {results.length}</p>

                <button
                    type="button"
                    className={isGrouped ? 'group-button active' : 'group-button'}
                    onClick={() => setIsGrouped(!isGrouped)}
                >
                    Gom theo video: {isGrouped ? 'BẬT' : 'TẮT'}
                </button>
            </div>

            {isGrouped ? (
                <VideoGroupList groups={groupByVideo(results)} onSelect={setSelected} />
            ) : (
                <div className="result-grid">
                    {results.map((result) => (
                        <ResultCard
                            key={`${result.video_id}_${result.keyframe_index}`}
                            result={result}
                            onSelect={() => setSelected(result)}
                        />
                    ))}
                </div>
            )}

            {selected && <ResultModal result={selected} onClose={() => setSelected(null)} />}
        </>
    )
}

export default ResultGrid