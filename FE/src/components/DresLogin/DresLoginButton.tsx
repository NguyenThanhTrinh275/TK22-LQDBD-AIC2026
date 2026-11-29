import { useDres } from '../../context/dresContext'
import { MOCK_EVALUATIONS } from '../../mocks/evaluations'
import DresLoginModal from './DresLoginModal'
import './DresLogin.css'

function DresButton() {
    const { username, evaluationId, isLoginOpen, openLogin, closeLogin } = useDres()
    const evaluation = MOCK_EVALUATIONS.find((item) => item.id === evaluationId)

    return (
        <>
            <button
                type="button"
                className={username ? 'dres-button connected' : 'dres-button'}
                onClick={openLogin}
            >
                {username
                    ? `🟢 ${username} · ${evaluation?.name ?? 'Chưa chọn evaluation'}`
                    : 'Đăng nhập DRES'}
            </button>

            {isLoginOpen && <DresLoginModal onClose={closeLogin} />}
        </>
    )
}

export default DresButton
