import type { SearchResult } from '../../types/result'
import { formatTime } from '../../utils/formatTime'
import { getKeyframeUrl } from '../../utils/getKeyframeUrl'

type ResultCardProps = {
    result: SearchResult
    label?: string
    onSelect: () => void
}

function ResultCard({ result, label, onSelect }: ResultCardProps) {
    // Chữ OCR / lời nói / caption khớp (nếu có) để kiểm tra nhanh
    const snippet = result.ocr_text || result.audio_text || result.best_aspect_caption || result.caption_text

    return (
        <button type="button" className="result-card" onClick={onSelect} title={snippet || undefined}>
            <img
                className="result-image"
                src={getKeyframeUrl(result)}
                alt={`${result.video_id}, frame ${result.keyframe_index}`}
                loading="lazy"
            />

            <span className="result-info">
                {label && <em>{label}</em>}
                <strong>{result.video_id}</strong>
                <span>
                    Frame: {result.keyframe_index} · {formatTime(result.timeMs)}
                </span>
                <span>Điểm: {result.score.toFixed(3)}</span>
                {snippet && <span className="result-snippet">{snippet}</span>}
            </span>
        </button>
    )
}

export default ResultCard
