import { useState } from 'react'
import type { SubmitCandidate, SubmitMode } from '../../types/submission'
import { buildDresPayload } from '../../utils/buildDresPayload'
import DresGate from '../DresLogin/DresGate'
import './SubmitPanel.css'

type SubmitPanelProps = {
    mode: SubmitMode
    candidate: SubmitCandidate
    onCancel: () => void
}

function SubmitPanel({ mode, candidate, onCancel }: SubmitPanelProps) {
    const [answer, setAnswer] = useState('')
    const [sentPayload, setSentPayload] = useState('')

    const payload = JSON.stringify(buildDresPayload(mode, candidate, answer), null, 2)
    const isMissingAnswer = mode === 'qa' && answer.trim() === ''
    const isSent = sentPayload === payload

    function handleConfirm() {
        console.log('Gửi nộp bài (giả lập):', {
            mode,
            videoId: candidate.videoId,
            timeMs: candidate.timeMs,
            answer: mode === 'qa' ? answer.trim() : null,
        })
        setSentPayload(payload)
    }

    return (
        <div className="submit-panel">
            <h3>
                Nộp {mode === 'qa' ? 'Q&A' : 'KIS'}: {candidate.videoId} · frame{' '}
                {candidate.frameId} · {candidate.timeMs} ms
            </h3>

            {mode === 'qa' && (
                <label>
                    Câu trả lời
                    <input
                        type="text"
                        value={answer}
                        placeholder="Ví dụ: màu đỏ"
                        onChange={(event) => setAnswer(event.target.value)}
                    />
                </label>
            )}

            <pre>{payload}</pre>

            <p className="submit-warning">Nộp sai bị trừ điểm. Hãy kiểm tra kỹ trước khi xác nhận.</p>

            <div className="submit-actions">
                <button type="button" onClick={onCancel}>
                    Hủy
                </button>
                <DresGate>
                    <button
                        type="button"
                        className="submit-confirm"
                        disabled={isMissingAnswer || isSent}
                        onClick={handleConfirm}
                    >
                        {isSent ? '✓ Đã nộp (giả lập)' : 'Xác nhận nộp'}
                    </button>
                </DresGate>
            </div>
        </div>
    )
}

export default SubmitPanel