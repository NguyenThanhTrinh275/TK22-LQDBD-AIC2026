import type { SearchResult, VideoGroup } from '../../types/result'
import ResultCard from './ResultCard'

type VideoGroupListProps = {
    groups: VideoGroup[]
    onSelect: (result: SearchResult) => void
}

function VideoGroupList({ groups, onSelect }: VideoGroupListProps) {
    return (
        <>
            {groups.map((group) => (
                <section key={group.video_id} className="video-group">
                    <h3>
                        {group.video_id} · {group.frames.length} frame · điểm trung bình{' '}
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

export default VideoGroupList