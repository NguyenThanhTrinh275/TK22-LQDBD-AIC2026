import { useState } from 'react'
import { useTaskMode } from '../../context/taskModeContext'
import { useTrake } from '../../context/trakeContext'
import type { SearchResult, SequenceResult } from '../../types/result'
import ResultModal from '../ResultModal/ResultModal'
import ResultCard from './ResultCard'
import './ResultGrid.css'

type SequenceListProps = {
    sequences: SequenceResult[]
}

// Kết quả tìm nhiều hành động: mỗi dòng là 1 chuỗi frame theo thứ tự thời gian
function SequenceList({ sequences }: SequenceListProps) {
    const [selected, setSelected] = useState<SearchResult | null>(null)
    const { mode } = useTaskMode()
    const { clearFrames, addFrame } = useTrake()

    function applyAsTrake(sequence: SequenceResult) {
        clearFrames()
        for (const frame of sequence.frames) {
            addFrame({ videoId: frame.video_id, frameId: frame.keyframe_index, timeMs: frame.timeMs })
        }
    }

    return (
        <>
            <p className="result-toolbar">Số chuỗi: {sequences.length}</p>

            {sequences.map((sequence, index) => (
                <section
                    key={`${sequence.video_id}_${sequence.frames.map((f) => f.keyframe_index).join('_')}`}
                    className="result-group"
                >
                    <h3 className="sequence-title">
                        <span>
                            #{index + 1} · {sequence.video_id} · điểm {sequence.score.toFixed(3)}
                            {sequence.all_sequences_count > 1 && ` · ${sequence.all_sequences_count} chuỗi`}
                        </span>
                        {mode === 'trake' && !sequence.video_id.startsWith('N') && (
                            <button type="button" className="group-button" onClick={() => applyAsTrake(sequence)}>
                                ➕ Dùng làm chuỗi TRAKE
                            </button>
                        )}
                    </h3>

                    <div className="result-grid">
                        {sequence.frames.map((frame, step) => (
                            <ResultCard
                                key={frame.keyframe_index}
                                result={frame}
                                label={`Hành động ${step + 1}`}
                                onSelect={() => setSelected(frame)}
                            />
                        ))}
                    </div>
                </section>
            ))}

            {selected && <ResultModal result={selected} onClose={() => setSelected(null)} />}
        </>
    )
}

export default SequenceList
