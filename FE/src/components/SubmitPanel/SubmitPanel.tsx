import { useState } from 'react'
import type { SubmitCandidate, SubmitMode } from '../../types/submission'
import { buildDresPayload } from '../../utils/buildDresPayload'
import './SubmitPanel.css'

type SubmitPanelProps = {
    candidate: SubmitCandidate
    onCancel: () => void
}

function SubmitPanel({ candidate, onCancel }: SubmitPanelProps) {
    const [mode, setMode] = useState<SubmitMode>('kis')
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
                Nộp {candidate.videoId} · frame {candidate.frameId} · {candidate.timeMs} ms
            </h3>

            <label>
                Loại nhiệm vụ
                <select value={mode} onChange={(event) => setMode(event.target.value as SubmitMode)}>
                    <option value="kis">KIS</option>
                    <option value="qa">Q&amp;A</option>
                </select>
            </label>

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
                <button
                    type="button"
                    className="submit-confirm"
                    disabled={isMissingAnswer || isSent}
                    onClick={handleConfirm}
                >
                    {isSent ? '✓ Đã nộp (giả lập)' : 'Xác nhận nộp'}
                </button>
            </div>
        </div>
    )
}

export default SubmitPanel