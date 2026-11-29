import type { ResultGroup, SearchResult } from '../../types/result'
import ResultCard from './ResultCard'

type GroupListProps = {
    groups: ResultGroup[]
    onSelect: (result: SearchResult) => void
}

function GroupList({ groups, onSelect }: GroupListProps) {
    return (
        <>
            {groups.map((group) => (
                <section key={group.key} className="result-group">
                    <h3>
                        {group.title} · {group.frames.length} frame · điểm trung bình{' '}
                        {group.averageScore.toFixed(3)}
                    </h3>

                    <div className="result-grid">
                        {group.frames.map((frame) => (
                            <ResultCard
                                key={frame.keyframe_index}
                                result={frame}
                                onSelect={() => onSelect(frame)}
                            />
                        ))}
                    </div>
                </section>
            ))}
        </>
    )
}

export default GroupList
