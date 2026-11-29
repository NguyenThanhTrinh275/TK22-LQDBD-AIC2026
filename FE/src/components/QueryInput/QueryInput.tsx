import './QueryInput.css'

type QueryInputProps = {
    value: string
    placeholder: string
    onChange: (value: string) => void
}

function QueryInput({ value, placeholder, onChange }: QueryInputProps) {
    return (
        <textarea
            className="query-input"
            rows={2}
            value={value}
            placeholder={placeholder}
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    event.currentTarget.form?.requestSubmit()
                }
            }}

        />
    )
}

export default QueryInput