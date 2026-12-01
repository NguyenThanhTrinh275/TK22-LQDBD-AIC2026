import { useDres } from '../../context/dresContext'
import DresLoginModal from './DresLoginModal'
import './DresLogin.css'

function DresButton() {
    const { username, evaluations, evaluationId, currentTask, isChecking, isLoginOpen, openLogin, closeLogin } =
        useDres()
    const evaluation = evaluations.find((item) => item.id === evaluationId)

    function getLabel() {
        if (isChecking) return 'Đang kiểm tra DRES...'
        if (!username) return 'Đăng nhập DRES'
        const task = currentTask?.name ? ` · task ${currentTask.name}` : ''
        return `🟢 ${username} · ${evaluation?.name ?? 'Chưa chọn evaluation'}${task}`
    }

    return (
        <>
            <button
                type="button"
                className={username ? 'dres-button connected' : 'dres-button'}
                onClick={openLogin}
            >
                {getLabel()}
            </button>

            {isLoginOpen && <DresLoginModal onClose={closeLogin} />}
        </>
    )
}

export default DresButton
