import { useTaskMode } from '../../context/taskModeContext'
import type { TaskMode } from '../../types/submission'
import './TaskModeSelect.css'

function TaskModeSelect() {
    const { mode, setMode } = useTaskMode()

    return (
        <label className="task-mode">
            Chế độ thi
            <select value={mode} onChange={(event) => setMode(event.target.value as TaskMode)}>
                <option value="kis">KIS</option>
                <option value="qa">Q&amp;A</option>
                <option value="trake">TRAKE</option>
            </select>
        </label>
    )
}

export default TaskModeSelect