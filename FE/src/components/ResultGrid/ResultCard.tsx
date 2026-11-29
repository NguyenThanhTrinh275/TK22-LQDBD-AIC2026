import type { SearchResult } from '../../types/result'
import { getKeyframeUrl } from '../../utils/getKeyframeUrl'


type ResultCardProps = {
    result: SearchResult
    onSelect: () => void
}

function ResultCard({ result, onSelect }: ResultCardProps) {
    return (
        <button type="button" className="result-card" onClick={onSelect}>
            <img
                className="result-image"
                src={getKeyframeUrl(result)}
                alt={`${result.video_id}, frame ${result.keyframe_index}`}
                loading="lazy"
            />

            <span className="result-info">
                <strong>{result.video_id}</strong>
                <span>Frame: {result.keyframe_index}</span>
                <span>Điểm: {result.score.toFixed(3)}</span>
            </span>
        </button>
    )
}

export default ResultCard
